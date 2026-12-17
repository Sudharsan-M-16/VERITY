"""Local-only Compose lifecycle, restart interlock and readiness checks."""
from contextlib import ExitStack
import errno
import ipaddress
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from urllib import request

from site_config import APPS, REPO, V2_REVISIONS


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def retry_candidates(services, expected, attempts):
    """Only retry failed members of a previously ready, explicitly running site."""
    require({n:i['Id'] for n,i in services.items()}==expected,'Site containers changed, run health')
    for db in ('db','identitydb'):
        state=services[db]['State']
        require(state['Running'] and state['Health']['Status']=='healthy',
                'Storage is not ready. Inspect status and start the site manually.')
    require(services['migrate']['State']['ExitCode']==0 and not services['migrate']['State']['Running'],
            'Migration state uncertain. Check the installation.')
    failed=[]
    for name in ('idp','api','peer','worker','prometheus','grafana'):
        info=services[name]
        state=info['State']
        if state['Running']:
            continue
        require(state['Status']=='exited' and state['ExitCode']!=0 and not state['OOMKilled'],
                'Stopped or memory-limited service requires operator inspection: '+name)
        require(attempts.get(info['Id'],0)<3,'Retry limit reached for '+name)
        failed.append(name)
    return failed


def run(*args, data=None):
    # Don't forward SQL, Docker inspect, credential files or request details on errors.
    result = subprocess.run(args, input=data, text=True, capture_output=True, timeout=600)
    require(result.returncode == 0, f'{args[0]} {args[1]} failed (exit {result.returncode})')
    return result.stdout.strip()


def atomic(path, data):
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)
    if sys.platform == 'linux':
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def local_engine():
    endpoint = os.getenv('DOCKER_HOST') or run(
        'docker', 'context', 'inspect', '--format', '{{.Endpoints.docker.Host}}')
    require(endpoint.startswith('unix:///') and not os.getenv('DOCKER_CONTEXT'),
            'Use the local Fedora Docker socket and unset DOCKER_CONTEXT')
    require(not any(os.getenv(key) for key in ('COMPOSE_FILE', 'COMPOSE_PROFILES',
                                               'COMPOSE_REMOVE_ORPHANS', 'COMPOSE_ENV_FILES')),
            'Clear conflicting COMPOSE overrides')


def verify_release(revision, spec):
    result = subprocess.run([sys.executable, str(REPO/'scripts/operator_sign.py'), 'verify',
                             revision, APPS[revision]], capture_output=True, timeout=120)
    require(result.returncode == 0,
            'Release verification failed. Check trust enrollment, signed BOM and local image.')
    for image in sorted(set(v['image'] for v in spec['services'].values())):
        info = run('docker', 'image', 'inspect', '--format', '{{.Id}}', image)
        require(info == image.split('@')[-1], 'Image identity mismatch for '+image)
    print('Verified enrolled signer and local images', revision, flush=True)


def inspect_space():
    print(run('free','-m'), run('df','-h',str(Path.home())))
    print(run('docker','ps','--format','{{.Names}} {{.Ports}}'))
    print(run('docker','compose','version'))


def available(networks, ports, *, wait_seconds=0):
    used = []
    ids = run('docker','network','ls','-q').split()
    for start in range(0,len(ids),80):
        output = run('docker','network','inspect','--format','{{json .IPAM.Config}}', *ids[start:start+80])
        for entry in output.splitlines():
            used.extend(ipaddress.ip_network(block['Subnet']) for block in json.loads(entry) or [] if block.get('Subnet'))
    for subnet in networks:
        proposed = ipaddress.ip_network(subnet)
        require(not any(proposed.overlaps(net) for net in used if net.version==4),
                'Docker network overlaps '+subnet)
    # A just-stopped source can leave loopback connections in TIME_WAIT. A
    # combined restore must use those exact ports for the recorded OIDC issuer.
    # Release the entire block between attempts. Never request address reuse.
    deadline = time.monotonic() + wait_seconds
    announced = False
    while True:
        try:
            with ExitStack() as probes:
                for port in ports:
                    probe = probes.enter_context(socket.socket())
                    probe.bind(('127.0.0.1', port))
            return
        except OSError as exc:
            if not wait_seconds or exc.errno != errno.EADDRINUSE or time.monotonic() >= deadline:
                raise RuntimeError(f'Loopback port {port} unavailable') from exc
            if not announced:
                print(f'Waiting up to {wait_seconds}s for the source ports to clear', flush=True)
                announced = True
            time.sleep(1)


def fresh(project, port, subnet):
    require(1024 <= port <= 65532 and 0 <= subnet <= 252, 'Invalid port or subnet block')
    require(shutil.disk_usage(Path.home()).free >= 2*1024**3, 'Less than 2 GiB free in Linux home')
    for kind in ('container','volume','network'):
        flags = ['-a'] if kind=='container' else []
        resources = run('docker',kind,'ls',*flags,'-q','--filter','label=com.docker.compose.project='+project)
        require(not resources, 'Existing Compose resources, choose a new site')
    # A conflicting hand-created volume need not carry Compose labels.
    volumes = set(run('docker','volume','ls','--format','{{.Name}}').split())
    require(not any(name.startswith(project+'_') for name in volumes), 'Existing site volume')
    available([f'10.111.{subnet+i}.0/24' for i in range(4)], range(port,port+4))


def wait(url, ca):
    context = ssl.create_default_context(cafile=ca)
    deadline = time.monotonic()+210
    while time.monotonic()<deadline:
        try:
            with request.urlopen(url, context=context, timeout=4) as response:
                return json.load(response)
        except (OSError, ValueError):
            time.sleep(2)
    raise RuntimeError('Readiness timeout '+url)


class Runtime:
    def __init__(self, root, cfg):
        self.root = root
        self.file = root/'compose.json'
        self.project = cfg['project']
        self.port = cfg['port']
        self.ca = str(root/'secrets/ca.crt')
        self.issuer = f'https://127.0.0.1:{self.port+2}/realms/verity'

    def compose(self, *args):
        return run('docker','compose','-p',self.project,'--env-file','/dev/null','-f',str(self.file),*args)

    def write(self, spec):
        atomic(self.file, spec)
        self.compose('config','--quiet')

    def sql(self, statement):
        return run('docker','exec','-i',self.project+'-db-1','psql','-XAtq','-v','ON_ERROR_STOP=1',
                   '-U','verity_bootstrap','verity',data=statement)

    def volumes(self, spec):
        for name in spec['volumes']:
            labels = json.loads(run('docker','volume','inspect','--format','{{json .Labels}}',
                                    self.project+'_'+name))
            require(labels.get('com.docker.compose.project')==self.project
                    and labels.get('com.docker.compose.volume')==name, 'Wrong site volume '+name)

    def containers(self, *names):
        ids = self.compose('ps','-a','-q',*names).split()
        if not ids:
            return {}
        services = {}
        for info in json.loads(run('docker','inspect',*ids)):
            labels = info['Config']['Labels']
            name = labels['com.docker.compose.service']
            require(labels['com.docker.compose.project']==self.project
                    and (not names or name in names)
                    and info['Name']=='/'+self.project+'-'+name+'-1',
                    'Unexpected site member. Check project labels.')
            services[name] = info
        return services

    def stop(self, *names):
        services = self.containers(*names)
        if not services:
            return
        # SIGTERM can produce a nonzero JVM exit. A manual stop alone can be
        # forgotten across daemon restart. Disarm before every maintenance stop.
        ids = [info['Id'] for info in services.values()]
        run('docker','update','--restart=no',*ids)
        writers = sorted(set(services).intersection(('api','peer','worker','idp')))
        others = sorted(set(services)-set(writers))
        for group in (writers, others):
            if group:
                self.compose('stop','-t','45',*group)
        for info in json.loads(run('docker','inspect',*ids)):
            require(not info['State']['Running'] and info['HostConfig']['RestartPolicy']['Name']=='no',
                    'Stop incomplete. Recheck the targeted site.')
        print('Stopped and disarmed',len(ids),'containers', flush=True)

    def arm(self, spec):
        services = self.containers()
        atomic(self.root/'running.json',{name:services[name]['Id'] for name in spec['services']})

    def disarm(self):
        atomic(self.root/'running.json',{})

    def retry(self, expected, attempts):
        services = self.containers()
        failed = retry_candidates(services,expected,attempts)
        for name in failed:
            cid=services[name]['Id']
            attempts[cid]=attempts.get(cid,0)+1
            print('Retrying',name,'attempt',attempts[cid],flush=True)
            run('docker','start',cid)
            if name=='idp':
                self.identity_ready()
        return failed

    def identity_ready(self):
        doc = wait(self.issuer+'/.well-known/openid-configuration', self.ca)
        require(doc['issuer']==self.issuer, 'Unexpected issuer')

    def ready(self, spec):
        self.identity_ready()
        for offset in (0,1,3):
            grafana = offset==3
            path = 'api/health' if grafana else 'actuator/health'
            status = wait(f'https://127.0.0.1:{self.port+offset}/'+path, self.ca)
            require(status.get('database')=='ok' if grafana else status.get('status')=='UP',
                    'Unhealthy endpoint '+path)
        services = self.containers()
        require(set(services)==set(spec['services']), 'Unexpected or incomplete container set')
        for name, service in spec['services'].items():
            self.inspect_service(name, service, services[name])
        self.volumes(spec)
        from site_check import monitor
        for attempt in range(20):
            try:
                monitor(self.root,self.port,v2=spec['services']['api']['image'] in {APPS[r] for r in V2_REVISIONS})
                break
            except (RuntimeError,OSError):
                if attempt==19:
                    raise
                time.sleep(3)
        print(f'Ready https://127.0.0.1:{self.port}/console/index.html '
              f'Grafana https://127.0.0.1:{self.port+3}',flush=True)

    def inspect_service(self, name, service, info):
        state, host = info['State'],info['HostConfig']
        require(info['Image']==service['image'].split('@')[-1], 'Wrong running image '+name)
        require(host['Memory']>0 and host['LogConfig']['Config'].get('max-file')=='3', 'Missing limits '+name)
        if name in ('api','peer','worker','migrate'):
            require(host['ReadonlyRootfs'] and 'ALL' in host['CapDrop']
                    and 'no-new-privileges:true' in host['SecurityOpt']
                    and info['Config']['User']=='10001:10001'
                    and 'noexec' in host['Tmpfs']['/tmp'], 'Runtime isolation mismatch '+name)
        if name=='migrate':
            require(state['Status']=='exited' and state['ExitCode']==0, 'Migration failed')
            return
        require(state['Running'], 'Service stopped '+name)
        policy = host['RestartPolicy']
        require(policy['Name']=='no','Unexpected daemon restart policy '+name)
        bindings = info['NetworkSettings']['Ports']
        bound = [f"{b['HostIp']}:{b['HostPort']}:{private.split('/')[0]}"
                 for private,items in bindings.items() for b in (items or [])]
        require(bound==service.get('ports',[]), 'Unexpected port mapping '+name)
        if name in ('db','identitydb'):
            require(state['Health']['Status']=='healthy', 'Database health failed')
        if name=='worker':
            addr = ipaddress.ip_address(info['NetworkSettings']['Networks'][self.project+'_finance']['IPAddress'])
            count = self.sql("SELECT count(*) FROM pg_stat_activity WHERE usename='verity_runtime' "
                             f"AND client_addr='{addr}'")
            require(int(count)>0,'Worker has no database session')
        print(name,'running',info['Image'][:19])
