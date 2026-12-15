"""Local persistent VERITY site controller. Run from Fedora WSL."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import sys
import time
import urllib.request

from site_config import CURRENT, OLD, REPO, APPS, initialize, profile, tls, write

os.umask(0o077)
os.chdir(REPO)


def run(*args, data=None):
    p = subprocess.run(args, input=data, text=True, capture_output=True)
    if p.returncode:
        raise RuntimeError(f'{args[0]} {args[1]} exited {p.returncode}: '+p.stderr[-320:])
    return p.stdout.strip()


def wait(url, ca):
    context = ssl.create_default_context(cafile=ca)
    for _ in range(100):
        try:
            with urllib.request.urlopen(url, context=context, timeout=4) as response:
                return json.load(response)
        except (OSError, ValueError):
            time.sleep(2)
    raise RuntimeError('Readiness timeout '+url)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('site')
    parser.add_argument('action',choices='install validate start stop restart status health logs plan rollback upgrade backup verify restore smoke rotate-tls rotate-monitor recreate audit check qualify serve preflight evidence rotate-wrap'.split())
    parser.add_argument('value',nargs='?')
    parser.add_argument('--port',type=int,default=58670)
    parser.add_argument('--subnet',type=int,default=40)
    parser.add_argument('--identity',action='store_true')
    parser.add_argument('--posting-port',type=int)
    parser.add_argument('--restore-subnet')
    a=parser.parse_args()
    project=a.site
    if not re.fullmatch('verity-[a-z][a-z0-9-]{2,28}',project):
        parser.error('Use verity- plus a short lowercase site name')
    root=Path.home()/'.local/share/verity-sites'/project
    s=root/'secrets'
    state=root/'site.json'
    if a.action=='preflight':
        print(run('free','-m'),run('df','-h',str(root.parent if root.parent.exists() else Path.home())))
        print(run('docker','ps','--format','{{.Names}} {{.Ports}}'))
        print(run('docker','compose','version'))
        return
    if a.action=='install' and not root.exists():
        if not (1024<=a.port<=65532 and 0<=a.subnet<=252):
            parser.error('Invalid port or subnet block')
        for kind in ['container','volume','network']:
            if run('docker',kind,'ls',*(['-a'] if kind=='container' else []),'-q','--filter','label=com.docker.compose.project='+project):
                raise RuntimeError('Existing Compose resources, choose a new name')
        for number in range(a.port,a.port+4):
            with socket.socket() as probe:
                probe.bind(('127.0.0.1',number))
        root.mkdir(parents=True)
        initialize(root,a.port)
        hashes={str(p.relative_to(s)):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in s.rglob('*') if p.is_file()}
        (root/'files.json').write_text(json.dumps(hashes))
        state.write_text(json.dumps(dict(project=project,port=a.port,subnet=a.subnet,revision=CURRENT)))
    if root.is_symlink() or root.stat().st_uid!=os.getuid() or root.stat().st_mode & 0o077:
        raise RuntimeError('Unsafe site root')
    lock=(root/'lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    cfg=json.loads(state.read_text())
    if cfg['project']!=project:
        raise RuntimeError('Project mismatch')
    port=cfg['port']
    marker=root/'initialized'
    file=root/'compose.json'
    def compose(*args):
        return run('docker','compose','-p',project,'--env-file','/dev/null','-f',str(file),*args)
    if a.action=='stop':
        print(compose('stop'))
        return
    if a.action=='logs':
        log=subprocess.run(['docker','compose','-p',project,'-f',file,'logs','--tail','100'],
                           capture_output=True,text=True,check=True).stdout
        for level in ['ERROR','WARN','INFO','FATAL']:
            print(level,log.count(level))
        return
    if a.action=='status':
        print(compose('ps','-a','--format','{{.Service}} {{.State}} {{.Health}}'))
        return
    if a.action in ['restore','verify']:
        import site_backup
        if a.action=='restore':
            print(site_backup.restore(root,project,a.value,posting_port=a.posting_port,subnet=a.restore_subnet,identity=a.identity))
        else:
            site_backup.verify(root,project,a.value)
            print('Verified',a.value)
        return
    if a.action in ('check','qualify','audit'):
        from site_check import monitor, check
        monitor(root,port)
        check(root,port,a.action=='qualify',a.action=='audit')
        return
    if a.action=='evidence':
        print(json.dumps(cfg))
        print(compose('ps','-a','--format','{{.Service}} {{.Image}} {{.State}} {{.Health}}'))
        print(run('docker','stats','--no-stream','--format','{{.Name}} {{.MemUsage}} {{.CPUPerc}}',
                  *compose('ps','-q').split()))
        return
    if a.action=='smoke':
        subprocess.run(['python3','scripts/site_finance.py',root,str(port)],check=True)
        return
    if a.action=='plan':
        print(cfg,'supported',APPS)
        return
    revision={'rollback':OLD,'upgrade':CURRENT}.get(a.action,cfg['revision'])
    if a.action in ['rollback','upgrade'] and a.value!=revision:
        parser.error('Supply the full planned target revision')
    subprocess.run(['python3','scripts/operator_sign.py','verify',revision,APPS[revision]],check=True)
    spec=profile(root,port,revision,cfg['subnet'],not marker.exists())
    for image in set(v['image'] for v in spec['services'].values()):
        if run('docker','image','inspect','--format','{{.Id}}',image)!=image.split('@')[-1]:
            raise RuntimeError('Image mismatch')
    def inventory():
        return {str(p.relative_to(s)):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in s.rglob('*') if p.is_file()}
    manifest=root/'files.json'
    if s.is_symlink() or s.stat().st_mode & 0o077 or s.stat().st_uid!=os.getuid():
        raise RuntimeError('Private credentials directory required')
    if inventory()!=json.loads(manifest.read_text()) or any(p.is_symlink() or p.stat().st_mode & 0o022 for p in [s,*s.rglob('*')]):
        raise RuntimeError('Secret files or permissions changed')
    if marker.exists():
        for name in spec['volumes']:
            if run('docker','volume','inspect','--format','{{index .Labels "com.docker.compose.project"}}',project+'_'+name)!=project:
                raise RuntimeError('Volume ownership mismatch')
    if a.action=='backup':
        import site_backup
        compose('stop','api','peer','worker','idp')
        print('Backup',site_backup.backup(root,project))
        return
    if a.action in ('rotate-tls','rotate-monitor','rotate-wrap'):
        if not marker.exists() and a.action!='rotate-tls':
            raise RuntimeError('Start site first')
        archive=root/secrets.token_hex(10)
        archive.mkdir()
        if a.action=='rotate-tls':
            tls(archive/'new',a.value)
            compose('stop','api','peer','grafana','prometheus','idp')
            (s/'tls').rename(archive/'previous')
            (archive/'new').rename(s/'tls')
            for path,source in [('ca.crt','ca.crt'),('api/server.ssl.key-store-password','password')]:
                (s/path).rename(archive/Path(path).name)
                write(s/path,(s/'tls'/source).read_text())
        elif a.action=='rotate-wrap':
            from site_config import key
            folder=s/'api'
            previous=folder/'VERITY_SOURCE_KEY_WRAP_PREVIOUS'
            active=folder/'VERITY_SOURCE_KEY_WRAP_ID'
            version=active.read_text() if active.exists() else 'legacy'
            compose('stop','api','peer')
            pending=run('docker','exec',project+'-db-1','psql','-XAtq','-U','verity_bootstrap','verity',
                        '-c',f"SELECT count(*) FROM provisioned_source_keys WHERE wrapping_key_id <> '{version}'")
            if pending!='0':
                raise RuntimeError('Start again and finish the previous rewrap with check')
            for item in [previous,folder/'VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID',active]:
                if item.exists():
                    item.rename(archive/item.name)
            (folder/'VERITY_SOURCE_KEY_WRAP').rename(previous)
            write(folder/'VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID',version)
            write(active,'wrap-'+secrets.token_hex(8))
            write(folder/'VERITY_SOURCE_KEY_WRAP',key())
        else:
            compose('stop','api','peer','prometheus')
            p=s/'api/VERITY_MONITOR_PASSWORD'
            p.rename(archive/p.name)
            write(p,secrets.token_hex(24))
        manifest.write_text(json.dumps(inventory()))
    file.write_text(json.dumps(spec,indent=2))
    compose('config','--quiet')
    print('Validated',root,revision,flush=True)
    if a.action in ('install','validate'):
        return
    if a.action!='health':
        if a.action in ('restart','upgrade','rollback','recreate'):
            compose('stop')
        force=['--force-recreate'] if a.action=='recreate' else []
        compose('up','-d','--wait',*force,'db','identitydb')
        compose('up','-d',*(['--force-recreate'] if a.action=='rotate-tls' else force),'idp')
        compose('up','--exit-code-from','migrate','--no-deps','migrate')
        print('Migration complete',flush=True)
    base=f'https://127.0.0.1:{port+2}/realms/verity'
    ca=str(s/'ca.crt')
    if wait(base+'/.well-known/openid-configuration',ca)['issuer']!=base:
        raise RuntimeError('Unexpected issuer')
    if not marker.exists():
        people=json.loads((s/'people.json').read_text())
        sql='BEGIN;\n'+''.join(f"""INSERT INTO operator_grants(issuer,subject,tenant_id,role,granted_by)
VALUES ('{base}','{p["subject"]}','demo-merchant-01','{p["role"]}','site-install') ON CONFLICT DO NOTHING;
""" for p in people)+'COMMIT;'
        run('docker','exec','-i',project+'-db-1','psql','-Xq','-v','ON_ERROR_STOP=1','-U','verity_bootstrap','verity',data=sql)
        marker.touch()
    if a.action!='health':
        if a.action in ('rotate-monitor','rotate-tls'):
            force=['--force-recreate']
        compose('up','-d',*force,'api','peer','worker','prometheus','grafana')
    for i in (0,1,3):
        status=wait(f'https://127.0.0.1:{port+i}/'+('api/health' if i==3 else 'actuator/health'),ca)
        if status.get('status')!='UP' and status.get('database')!='ok':
            raise RuntimeError('Unhealthy endpoint')
    for name,service in spec['services'].items():
        if name=='migrate':
            continue
        info=json.loads(run('docker','inspect',project+'-'+name+'-1'))[0]
        if not info['State']['Running'] or info['Image']!=service['image'].split('@')[-1]:
            raise RuntimeError('Unexpected service '+name)
        if name in ('api','peer','worker'):
            hc=info['HostConfig']
            if not (hc['ReadonlyRootfs'] and 'ALL' in hc['CapDrop'] and
                    'no-new-privileges:true' in hc['SecurityOpt'] and info['Config']['User']=='10001:10001'):
                raise RuntimeError('Runtime isolation mismatch '+name)
        if name in ('db','identitydb') and info['State']['Health']['Status']!='healthy':
            raise RuntimeError('Database health failed')
        if name=='worker':
            worker_ip=info['NetworkSettings']['Networks'][project+'_finance']['IPAddress']
            count=run('docker','exec',project+'-db-1','psql','-XAtq','-U','verity_bootstrap','verity',
                      '-c',f"SELECT count(*) FROM pg_stat_activity WHERE usename='verity_runtime' AND client_addr='{worker_ip}'")
            if not int(count):
                raise RuntimeError('Worker has no database session')
        if name in ('db','identitydb','prometheus','worker') and any(info['NetworkSettings']['Ports'].values()):
            raise RuntimeError('Unexpected port mapping')
        print(name,'running',info['Image'][:19])
    from site_check import monitor
    for attempt in range(15):
        try:
            monitor(root,port)
            break
        except (RuntimeError,OSError):
            if attempt==14:
                raise
            time.sleep(3)
    cfg['revision']=revision
    state.write_text(json.dumps(cfg))
    print(f'Ready https://127.0.0.1:{port}/console/index.html Grafana https://127.0.0.1:{port+3}',flush=True)
    if a.action=='serve':
        lock.close()
        while compose('ps','-q'):
            time.sleep(15)


if __name__=='__main__':
    main()
