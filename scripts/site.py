"""Manage one loopback-only, persistent VERITY site from Fedora WSL."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import time
from uuid import UUID

from site_config import V2, V21, V2_REVISIONS, CURRENT, OLD, LEGACY, REPO, APPS, initialize, profile, key, supplied_tls, tls, write
from site_runtime import Runtime, atomic, fresh, inspect_space, local_engine, require, run, verify_release
import site_backup
import site_queue

ACTIONS = """
preflight install validate start serve stop restart recreate health status logs evidence public
plan rollback upgrade backup snapshot verify restore retention smoke product-demo dispute-demo audit check qualify
history mark rotate-tls rotate-monitor rotate-wrap rewrap governance alert-drill queue queue-limit queue-drill
""".split()


def inventory(folder):
    site_backup.private_directory(folder)
    result = {}
    for item in folder.rglob('*'):
        require(not item.is_symlink() and item.stat().st_uid==os.getuid()
                and not item.stat().st_mode & 0o022, 'Unsafe secret ownership or permissions')
        if item.is_dir():
            continue
        require(item.is_file() and item.stat().st_size>0,'Missing or empty secret')
        result[str(item.relative_to(folder))] = hashlib.sha256(item.read_bytes()).hexdigest()
    return result


def install(root,args):
    port = args.port if args.port is not None else 58670
    subnet = args.subnet if args.subnet is not None else 40
    revision = getattr(args,'value',None) or V21
    require(revision in (CURRENT,*V2_REVISIONS),'Install requires the full commercial or V2 revision')
    fresh(root.name,port,subnet)
    verify_release(revision,profile(root,port,revision,subnet,True))
    require(root.resolve()==root,'Indirect site directory')
    root.mkdir(mode=0o700,parents=True)
    try:
        initialize(root,port,args.certificates)
        atomic(root/'files.json',inventory(root/'secrets'))
        cfg = dict(project=root.name,port=port,subnet=subnet,revision=revision)
        if revision == V21:
            cfg['platform'] = 'v21'
        atomic(root/'site.json',cfg)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError, KeyboardInterrupt):
        # Only the exclusive mkdir above can enter here. Nothing has started.
        incomplete = root.with_name('.'+root.name+'-incomplete-'+secrets.token_hex(10))
        root.rename(incomplete)
        print('Kept incomplete installation in',incomplete.name,file=sys.stderr)
        raise


def validate_material(root):
    expect = json.loads((root/'files.json').read_bytes())
    s = root/'secrets'
    require(inventory(s)==expect,'Secret files changed. Recover the exact private set before starting.')
    for path in ('api/VERITY_MONITOR_PASSWORD','api/VERITY_SOURCE_KEY_WRAP','api/VERITY_SIGNING_KEYS',
                 'idp/password','tls/server.key','tls/web.p12','tls/trust.p12','people.json','realm.json',
                 'grafana','ca.crt','db/bootstrap','identitydb/bootstrap','migration/VERITY_MIGRATION_PASSWORD'):
        require(path in expect,'Mandatory deployment material missing')


def provision(runtime, revision=CURRENT):
    people = json.loads((runtime.root/'secrets/people.json').read_text())
    rows = []
    for p in people:
        subject,role,tenant = UUID(p['subject']),p['role'],p.get('tenant','demo-merchant-01')
        require(tenant in ('demo-merchant-01','demo-merchant-02')
                and role in ('ADMIN','ANALYST','REVIEWER','AUDITOR'),'Unexpected bootstrap grant')
        rows.append(f"('{runtime.issuer}','{subject}','{tenant}','{role}','site-install')")
    # Only a new V2 bootstrap chooses defaults. Restart, upgrade and restore
    # retain database policy, including an explicitly disabled benchmark gate.
    limits = """
        SELECT configure_queue_limit(NULL,256,128)
          WHERE NOT EXISTS(SELECT FROM queue_admission_limits WHERE tenant_id IS NULL);
        SELECT configure_queue_limit(t.tenant_id,64,32) FROM tenants t
          WHERE NOT EXISTS(SELECT FROM queue_admission_limits q WHERE q.tenant_id=t.tenant_id);
    """ if revision in V2_REVISIONS else ""
    count=runtime.sql("""BEGIN;""" + limits + """
        CREATE TEMP TABLE initial_grants AS SELECT issuer,subject,tenant_id,role,granted_by
          FROM operator_grants WITH NO DATA;
        INSERT INTO initial_grants VALUES """ + ','.join(rows) + """;
        INSERT INTO operator_grants(issuer,subject,tenant_id,role,granted_by)
          SELECT * FROM initial_grants ON CONFLICT DO NOTHING;
        SELECT count(*) FROM initial_grants JOIN operator_grants USING (issuer,subject,tenant_id,role);
        COMMIT;""")
    require(int(count)==len(rows),'Incomplete operator initialization')
    (runtime.root/'initialized').touch(exist_ok=False)


def rotate(runtime,action,value):
    root = runtime.root
    require((root/'initialized').exists(),'Start the site first')
    archive = root/('rotation-'+secrets.token_hex(10))
    archive.mkdir()
    material = root/'secrets'
    next_set = archive/'new'
    shutil.copytree(material,next_set)
    folder = next_set/'api'
    if action=='rotate-tls':
        (next_set/'tls').rename(archive/'original-tls')
        tls(next_set/'tls',value)
        for path,source in [('ca.crt','ca.crt'),('api/server.ssl.key-store-password','password')]:
            (next_set/path).rename(archive/Path(path).name)
            write(next_set/path,(next_set/'tls'/source).read_text())
        affected=('api','peer','grafana','prometheus','idp')
    elif action=='rotate-wrap':
        active = folder/'VERITY_SOURCE_KEY_WRAP_ID'
        previous = folder/'VERITY_SOURCE_KEY_WRAP_PREVIOUS'
        version = active.read_text() if active.exists() else 'legacy'
        require(re.fullmatch('legacy|wrap-[0-9a-f]{16}',version),'Unknown wrapping version')
        affected=('api','peer')
        pending=runtime.sql(f"SELECT count(*) FROM provisioned_source_keys WHERE wrapping_key_id <> '{version}'")
        require(pending=='0','Run rewrap to finish the prior wrapping transition')
        for item in [previous,folder/'VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID',active]:
            if item.exists():
                item.rename(archive/item.name)
        (folder/'VERITY_SOURCE_KEY_WRAP').rename(previous)
        write(folder/'VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID',version)
        write(active,'wrap-'+secrets.token_hex(8))
        write(folder/'VERITY_SOURCE_KEY_WRAP',key())
    else:
        password = folder/'VERITY_MONITOR_PASSWORD'
        password.rename(archive/password.name)
        write(password,secrets.token_hex(24))
        affected=('api','peer','prometheus')
    manifest = inventory(next_set)
    shutil.copy2(root/'files.json',archive/'previous.json')
    # Keep both the old material and its supervision live until preflight passes.
    runtime.disarm()
    runtime.stop(*affected)
    material.rename(archive/'previous')
    next_set.rename(material)
    atomic(root/'files.json',manifest)
    print('Preserved prior set in',archive.name)
    return archive/'previous'


def start(runtime,cfg,spec,action):
    # Controller gates the dependency order. No application can serve new schema
    # traffic before an isolated successful migration and issuer readiness.
    if action in ('restart','upgrade','rollback','recreate'):
        runtime.stop()
    recreate = ['--force-recreate'] if action=='recreate' else []
    runtime.compose('up','-d','--wait',*recreate,'db','identitydb')
    runtime.compose('up','-d',*recreate,'idp')
    runtime.compose('up','--exit-code-from','migrate','--no-deps','migrate')
    print('Migration complete',flush=True)
    runtime.identity_ready()
    if cfg['revision'] in V2_REVISIONS:
        # Apply the site rule before opening writers, including on upgrades
        # from an initialized site where provision() must never run again.
        runtime.sql((REPO/'infra/managed-tenant-admission.sql').read_text(encoding='utf-8'))
    if not (runtime.root/'initialized').exists():
        provision(runtime,cfg['revision'])
        spec = profile(runtime.root,runtime.port,cfg['revision'],cfg['subnet'],False,cfg.get('platform'))
        runtime.write(spec)
        # Remove the one-use realm import and bootstrap credential mounts.
        runtime.compose('up','-d','--force-recreate','idp')
        runtime.identity_ready()
    services = ['api','peer','worker','prometheus','grafana']
    if cfg['revision'] in V2_REVISIONS:
        site_queue.warn_if_unbounded(runtime)
        # V24 schedules overlapping debit projections. Never serve pre-rule-2
        # case heads after an upgrade, even when resuming an interrupted start.
        runtime.compose('up','-d',*recreate,'worker')
        services.remove('worker')
        for attempt in range(61):
            if runtime.sql('SELECT EXISTS (SELECT FROM projection_refreshes WHERE pending)')=='f':
                break
            require(attempt<60,'Pending projection refreshes. Inspect the worker and retry start.')
            time.sleep(2)
    runtime.compose('up','-d',*recreate,*services)
    runtime.ready(spec)
    atomic(runtime.root/'site.json',cfg)
    runtime.arm(spec)


def log_levels(lines):
    """Summarize the first severity field per line, never the message text."""
    levels = dict.fromkeys(('FATAL','ERROR','WARN','INFO','OTHER'),0)
    pattern = re.compile(r'(?:^|\s)(?:level=)?(fatal|panic|error|warn(?:ing)?|info|log)(?=[:\s]|$)',re.I)
    for line in lines.splitlines():
        marker = pattern.search(line)
        name = marker[1].upper() if marker else 'OTHER'
        levels[{'PANIC':'FATAL','WARNING':'WARN','LOG':'INFO'}.get(name,name)] += 1
    return levels


def target(action, revision):
    """Only adjacent tested application changes. No reverse schema operations."""
    if action == 'upgrade':
        return {LEGACY: OLD, OLD: CURRENT, CURRENT: V2, V2: V21, V21: None}[revision]
    if action == 'rollback':
        return {LEGACY: LEGACY, OLD: LEGACY, CURRENT: OLD, V2: None, V21: V2}[revision]
    raise ValueError('Unknown transition')


def observe(runtime,action,cfg):
    if action=='plan':
        print(cfg,'supported',APPS)
        for change in ('upgrade','rollback'):
            print(change,target(change,cfg['revision']) or 'unavailable for this revision')
        if cfg['revision']==CURRENT:
            print('V2 requires online databases for a paired backup. No rollback on migrated volumes.')
    elif action=='stop':
        runtime.disarm()
        runtime.stop()
    elif action=='logs':
        known = profile(runtime.root,cfg['port'],cfg['revision'],cfg['subnet'],False,cfg.get('platform'))['services']
        names = set(runtime.containers())
        require(names <= known.keys(), 'Unexpected site service')
        counts = {name:log_levels(runtime.compose('logs','--tail','100','--no-color',
                                                 '--no-log-prefix',name)) for name in sorted(names)}
        print(json.dumps(counts,indent=2))
    elif action=='status':
        print(runtime.compose('ps','-a','--format','{{.Service}} {{.State}} {{.Health}}'))
    else:
        print(json.dumps(cfg))
        running = []
        for name,info in runtime.containers().items():
            print(name,info['Image'],info['State']['Status'],'restarts',info['RestartCount'])
            if info['State']['Running']:
                running.append(info['Id'])
        if running:
            print(run('docker','stats','--no-stream','--format','{{.Name}} {{.MemUsage}} {{.CPUPerc}}',*running))


def verify_site(runtime,action,value,revision):
    from site_check import monitor, check, history
    root,port = runtime.root,runtime.port
    monitor(root,port,v2=revision in V2_REVISIONS)
    if action=='smoke':
        from site_finance import run as financial_check
        print(json.dumps(financial_check(root,port,'smoke'),sort_keys=True))
    elif action=='product-demo':
        from site_finance import product_demo
        print(json.dumps(product_demo(root,port),sort_keys=True))
    elif action=='dispute-demo':
        from site_dispute import exercise
        print(json.dumps(exercise(root,port,revision,value),sort_keys=True))
    elif action=='governance':
        from site_governance import exercise
        exercise(root,port)
    elif action in ('mark','history'):
        require(action=='mark' or value is not None,'Provide the timestamp from mark')
        history(root,port,site_backup.continuity(root),value)
    else:
        check(root,port,qualify=action=='qualify',audit=action=='audit',rewrap=action=='rewrap')


def execute(runtime,cfg,args):
    root,project = runtime.root,runtime.project
    action,value = args.action,args.value
    if action=='public':
        validate_material(root)
        pem=(root/'secrets/ca.crt').read_text()
        der=ssl.PEM_cert_to_DER_cert(pem)
        print(json.dumps(dict(site=root.name,port=runtime.port,sha256=hashlib.sha256(der).hexdigest(),
                              der=base64.b64encode(der).decode())))
        return
    if action in ('status','logs','plan','stop','evidence'):
        return observe(runtime,action,cfg)
    if action=='verify':
        site_backup.verify(root,project,value)
        print('Verified',value)
        return
    if action=='retention':
        return site_backup.retention(root,project)
    if action=='restore':
        require(not args.identity or not runtime.compose('ps','-q'),'Stop the source for a combined restore')
        print(site_backup.restore(root,project,value,posting_port=args.posting_port,
                                  subnet=args.restore_subnet,identity=args.identity))
        return
    if action=='install':
        require(value in (None,cfg['revision']),'Already installed. Use plan for a revision change.')
        require(args.port in (None,cfg['port']) and args.subnet in (None,cfg['subnet']),
                'Installed site has different coordinates. Use its existing values.')
        if args.certificates:
            supplied = supplied_tls(args.certificates)
            require(all((root/'secrets/tls'/name).read_bytes()==data for name,data in supplied.items()),
                    'Installed certificates differ. Use rotate-tls for a planned replacement.')
    if action in ('rollback','upgrade'):
        revision = target(action,cfg['revision'])
        require(revision is not None,f'No compatible {action} for this revision')
        require(value==revision,'Supply the full target revision from plan')
        if V21 in (cfg['revision'],revision):
            require(cfg.get('platform','v21')=='v21','Unsupported deployment platform')
            cfg['platform']='v21'
        cfg['revision']=revision
    bootstrap = not (root/'initialized').exists()
    entering_v2 = action=='upgrade' and cfg['revision'] in V2_REVISIONS
    require(not entering_v2 or not bootstrap,'Start and verify the source before upgrading')
    spec = profile(root,cfg['port'],cfg['revision'],cfg['subnet'],bootstrap,cfg.get('platform'))
    validate_material(root)
    verify_release(cfg['revision'],spec)
    if not bootstrap:
        runtime.volumes(spec)
    if action in ('queue','queue-limit'):
        require(not bootstrap,'Start the site first')
        members = runtime.containers('db')
        require(set(members)=={'db'}, 'Financial database unavailable')
        runtime.inspect_service('db',spec['services']['db'],members['db'])
        require(runtime.sql("SELECT EXISTS(SELECT 1 FROM flyway_schema_history WHERE version='26' AND success)")=='t',
                'Queue controls require V2 migration 26')
        print(json.dumps(site_queue.report(runtime,action,value),indent=2))
        site_queue.warn_if_unbounded(runtime)
        return
    if action in ('check','qualify','audit','mark','history','smoke','product-demo','dispute-demo','rewrap','governance'):
        require(not bootstrap,'Start the site first')
        return verify_site(runtime,action,value,cfg['revision'])
    if action=='health':
        require(not bootstrap,'Start the site first')
        if cfg['revision'] in V2_REVISIONS:
            site_queue.warn_if_unbounded(runtime)
        return runtime.ready(spec)
    if action=='queue-drill':
        require(not bootstrap and cfg['revision'] in V2_REVISIONS,'Requires an initialized V2 rehearsal')
        from site_pressure import exercise
        runtime.ready(spec)
        print(json.dumps(exercise(runtime),sort_keys=True))
        return
    if action=='alert-drill':
        from site_check import interruption
        runtime.disarm()
        interruption(runtime,spec)
        return runtime.arm(spec)
    if action not in ('install','validate') and not action.startswith('rotate-'):
        runtime.disarm()
    if action in ('backup','snapshot') or entering_v2:
        require(not bootstrap,'Start the site first')
        runtime.stop('api','peer','worker','idp')
        print('Backup',site_backup.backup(root,project),flush=True)
        if action=='backup':
            return
        if entering_v2:
            # The snapshot still binds the old revision. From this point a
            # crash must resume with V2 even if only part of Flyway committed.
            atomic(root/'site.json',cfg)
    previous = None
    if action.startswith('rotate-'):
        previous = rotate(runtime,action,value)
        validate_material(root)
    runtime.write(spec)
    print('Validated',project,cfg['revision'],flush=True)
    if action not in ('install','validate'):
        start(runtime,cfg,spec,action)
    if previous:
        from site_check import confirm_rotation
        confirm_rotation(root,runtime.port,previous,action)


def supervise(runtime):
    """No automatic writer startup on WSL or Docker restart. One local supervisor."""
    import fcntl
    root=runtime.root
    attempts={}
    while True:
        time.sleep(5)
        running=runtime.compose('ps','-q').split()
        if len(running)==8:
            continue
        with (root/'lock').open('a') as lock:
            try:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            if not runtime.compose('ps','-q'):
                return
            expected=json.loads((root/'running.json').read_bytes())
            if not expected:
                continue
            cfg=json.loads((root/'site.json').read_bytes())
            require(cfg['project']==root.name,'Unexpected project')
            spec=profile(root,cfg['port'],cfg['revision'],cfg['subnet'],False,cfg.get('platform'))
            validate_material(root)
            verify_release(cfg['revision'],spec)
            runtime.volumes(spec)
            failed=runtime.retry(expected,attempts)
            if failed:
                with (root/'operations.jsonl').open('a') as log:
                    print(json.dumps(dict(started=int(time.time()),action='retry',members=failed)),file=log)


def main():
    import fcntl
    os.umask(0o077)
    os.chdir(REPO)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('site')
    parser.add_argument('action', choices=ACTIONS)
    parser.add_argument('value',nargs='?')
    parser.add_argument('--port',type=int)
    parser.add_argument('--subnet',type=int)
    parser.add_argument('--certificates',type=Path)
    parser.add_argument('--identity',action='store_true')
    parser.add_argument('--posting-port',type=int)
    parser.add_argument('--restore-subnet')
    args=parser.parse_args()
    if not re.fullmatch('verity-[a-z][a-z0-9-]{2,28}',args.site):
        parser.error('Use verity- plus a short lowercase site name')
    if args.action!='install' and any(v is not None for v in (args.port,args.subnet,args.certificates)):
        parser.error('Site coordinates and --certificates are install options')
    if args.action!='restore' and (args.identity or args.posting_port or args.restore_subnet):
        parser.error('Recovery options require restore')
    if args.action in ('queue','queue-limit'):
        site_queue.parse(args.action,args.value)
    elif args.value and args.action not in ('install','verify','restore','upgrade','rollback','rotate-tls','history','dispute-demo'):
        parser.error('Unexpected argument for '+args.action)
    local_engine()
    if args.action=='preflight':
        return inspect_space()
    root=Path.home()/'.local/share/verity-sites'/args.site
    if args.action=='install' and not root.exists():
        install(root,args)
    require(root.exists() and root.resolve()==root,'Unknown or indirect site directory')
    site_backup.private_directory(root)
    if args.action=='serve':
        supervisor=(root/'supervisor.lock').open('a')
        fcntl.flock(supervisor,fcntl.LOCK_EX|fcntl.LOCK_NB)
    with (root/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        cfg=json.loads((root/'site.json').read_bytes())
        require(cfg['project']==args.site and cfg['revision'] in APPS,'Site metadata mismatch')
        runtime=Runtime(root,cfg)
        outcome='incomplete'
        started=int(time.time())
        try:
            execute(runtime,cfg,args)
            outcome='ok'
        finally:
            with (root/'operations.jsonl').open('a') as log:
                print(json.dumps(dict(started=started,finished=int(time.time()),action=args.action,
                                      target=cfg['revision'],outcome=outcome)),file=log)
    if args.action=='serve':
        supervise(runtime)


if __name__=='__main__':
    try:
        main()
    except BlockingIOError:
        sys.exit('Site busy. Wait for the current operation.')
    except RuntimeError as exc:
        sys.exit('Site operation stopped: '+str(exc))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit('Site operation stopped ('+type(exc).__name__+'). Check preflight, status and logs.')
