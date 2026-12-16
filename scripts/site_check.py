"""Exercise local operator login without storing cookies or tokens."""
import base64
import hashlib
import hmac
import html
from http.client import HTTPSConnection
from http.cookiejar import CookieJar
import json
import re
import ssl
import struct
import time
from urllib import request, parse, error


def require(value, label):
    if not value:
        raise RuntimeError(label)


def login(root, port, actor):
    """Return a request function and a logout callback for a synthetic operator."""
    s = root/'secrets'
    base = 'https://127.0.0.1:'
    site = base+str(port)
    idp = base+str(port+2)
    ctx = ssl.create_default_context(cafile=str(s/'ca.crt'))
    jar = CookieJar()
    client = request.build_opener(request.HTTPCookieProcessor(jar),request.HTTPSHandler(context=ctx))
    def fetch(url,fields=None,headers=None):
        payload = (json.dumps(fields).encode() if headers else parse.urlencode(fields).encode()) if fields is not None else None
        with client.open(request.Request(url,data=payload,headers=headers or {}),timeout=15) as r:
            return r.read().decode()
    page = fetch(site+'/oauth2/authorization/operator')
    for fields in [dict(username=actor['name'],password=actor['password']),None]:
        form = re.search(r'<form[^>]+action="([^"]+)"',page)
        require(form,'Expected login form')
        target = html.unescape(form[1])
        require(target.startswith(idp+'/realms/verity/login-actions/'),'Unexpected login origin')
        if fields is None:
            counter_file=root/('last-check-counter-'+actor['name'])
            if counter_file.exists():
                until=30*(int(counter_file.read_text())+1)-time.time()
                if 0 < until <= 30:
                    time.sleep(until+1)
            if time.time()%30 > 27:
                time.sleep(4)
            counter_file.write_text(str(int(time.time())//30))
            mac=hmac.new(actor['otp'].encode(),struct.pack('>Q',int(time.time())//30),hashlib.sha1).digest()
            offset=mac[-1]&15
            value=(int.from_bytes(mac[offset:offset+4],'big')&0x7fffffff)%1000000
            fields={'otp':f'{value:06}'}
        page=fetch(target,fields)
    path='/api/v1/console/identity'
    identity=json.loads(fetch(site+path))
    require(identity['roles']==[actor['role']] and identity['tenant']==actor.get('tenant','demo-merchant-01'),'Unexpected grant')
    peer=base+str(port+1)
    require(json.loads(fetch(peer+path))['username']==identity['username'],'Peer session mismatch')
    def logout():
        result=fetch(site+'/api/v1/console/logout',{}, {'X-CSRF-TOKEN':identity['csrfToken']})
        require(result.startswith(idp+'/realms/verity/protocol/openid-connect/logout?'),'Logout endpoint')
        fetch(result)
        try:
            fetch(peer+path)
            raise RuntimeError('Logout did not end session')
        except error.HTTPError as exc:
            require(exc.code in (401,403),'Unexpected logout status')
        print('Verified operator login, TOTP, shared session and logout')
    return fetch,identity,logout


def check(root, port, qualify=False, audit=False, rewrap=False):
    s = root/'secrets'
    site = f'https://127.0.0.1:{port}'
    ctx = ssl.create_default_context(cafile=str(s/'ca.crt'))
    actors = json.loads((s/'people.json').read_text())
    actor = actors[3 if audit else 0]
    fetch,identity,logout = login(root,port,actor)
    try:
        exercise(root,site,port,ctx,fetch,identity,qualify,audit,rewrap)
    finally:
        logout()
    if audit and len(actors)>4:
        other,_,end = login(root,port,actors[4])
        try:
            report=json.loads(other(site+'/api/v1/reports/integrity'))
            require(not any(report[k] for k in ('sources','balances','payouts','adjustments')),
                    'Expected the second synthetic ledger to remain empty')
            print('Verified second tenant report')
        finally:
            end()


def exercise(root,site,port,ctx,fetch,identity,qualify,audit,rewrap):
    s=root/'secrets'
    if audit:
        expected=root/'cutoff.json'
        url=site+'/api/v1/reports/integrity'
        if not expected.exists():
            observed=json.loads(fetch(url))
            with expected.open('x') as out:
                json.dump(observed,out)
        prior=json.loads(expected.read_bytes())
        query='?'+parse.urlencode({'asOf':prior['asOf']})
        require(json.loads(fetch(url+query))==prior,'Historical integrity report changed')
        csv=fetch(url+'.csv'+query).encode()
        require(hashlib.sha256(csv).hexdigest()==prior['csvSha256'],'Historical CSV differs')
        print('Verified cutoff and export fingerprint',prior['csvSha256'])
    if qualify:
        import secrets
        from site_finance import submit, fixture
        headers={'X-CSRF-TOKEN':identity['csrfToken'],'Content-Type':'application/json'}
        def post(path, data):
            return fetch(site+'/api/v1/admin/'+path,data,headers)
        from uuid import uuid4
        grant=json.loads(post('operators',dict(subject=str(uuid4()),role='AUDITOR')))
        for _ in range(2):
            post('operators/'+grant['id']+'/revoke',{})
        print('Synthetic grant and repeated revocation passed')
        prefix='trial-'+secrets.token_hex(6)
        pair=[(prefix+str(i),secrets.token_bytes(32)) for i in range(2)]
        for i,(name,secret) in enumerate(pair):
            data=dict(keyId=name,secret=base64.b64encode(secret).decode())
            if i==0:
                data['source']='BANK'
            post('source-keys'+('/'+pair[0][0]+'/rotate' if i else ''),data)
        event=next(r for r in fixture('smoke') if r['source']=='BANK')
        receipts=[submit(port,ctx,k,event) for k in pair]
        require(receipts[0]==receipts[1] and receipts[0][0]==200,'Overlap replay failed')
        post('signing-keys/'+pair[0][0]+'/revoke',{})
        try:
            submit(port,ctx,pair[0],event)
        except RuntimeError as exc:
            require('401' in str(exc),'Unexpected retirement result')
        else:
            raise RuntimeError('Retired key accepted')
        require(submit(port,ctx,pair[1],event)==receipts[0],'Replacement replay changed')
        post('signing-keys/'+pair[1][0]+'/revoke',{})
        print('Managed overlap, retirement and replacement replay passed')
    if rewrap:
        require((s/'api/VERITY_SOURCE_KEY_WRAP_PREVIOUS').exists(),'No previous wrapping key')
        headers={'X-CSRF-TOKEN':identity['csrfToken']}
        version=(s/'api/VERITY_SOURCE_KEY_WRAP_ID').read_text()
        for _ in range(100):
            changed=json.loads(fetch(site+'/api/v1/admin/source-keys/rewrap?targetVersion='+parse.quote(version),{},headers))['changed']
            print('Rewrapped',changed)
            if not changed:
                break
        require(changed==0,'More keys to rewrap')


def grafana(root,port,path,body=None):
    s=root/'secrets'
    ctx=ssl.create_default_context(cafile=str(s/'ca.crt'))
    url=f'https://127.0.0.1:{port+3}/api/'+path
    auth=base64.b64encode(b'admin:'+(s/'grafana').read_bytes()).decode()
    req=request.Request(url,data=json.dumps(body).encode() if body else None,
                        headers={'Authorization':'Basic '+auth,'Content-Type':'application/json'})
    with request.urlopen(req,context=ctx,timeout=8) as response:
        return json.load(response)


def confirm_rotation(root, port, previous, action):
    """Check the local monitor's transition without printing credentials or responses."""
    current=root/'secrets'
    if action=='rotate-monitor':
        ctx=ssl.create_default_context(cafile=str(current/'ca.crt'))
        for offset in (0,1):
            for directory,expected in ((current,200),(previous,401)):
                password=(directory/'api/VERITY_MONITOR_PASSWORD').read_bytes()
                auth=base64.b64encode(b'monitor:'+password).decode()
                client=HTTPSConnection('127.0.0.1',port+offset,context=ctx,timeout=8)
                try:
                    client.request('GET','/actuator/prometheus',headers={'Authorization':'Basic '+auth})
                    require(client.getresponse().status==expected,'Monitor rotation check failed')
                finally:
                    client.close()
        print('Monitor replacement verified on both instances')
    if action=='rotate-tls' and (current/'ca.crt').read_bytes()!=(previous/'ca.crt').read_bytes():
        ctx=ssl.create_default_context(cafile=str(previous/'ca.crt'))
        # A locally generated replacement CA is completely independent. A
        # supplied chain can intentionally share anchors with its predecessor.
        if (current/'tls/ca.key').exists():
            client=HTTPSConnection('127.0.0.1',port,context=ctx,timeout=8)
            try:
                client.connect()
                raise RuntimeError('Previous local root still validates the replacement')
            except ssl.SSLCertVerificationError:
                print('Previous local TLS anchor rejected the replacement as expected')
            finally:
                client.close()


def query(root,port,expr,at=None):
    when=int(time.time()) if at is None else at
    model=dict(refId='A',expr=expr,datasource={'uid':'verity-prometheus','type':'prometheus'},
               instant=True,range=False,format='time_series',intervalMs=15000,maxDataPoints=50)
    result=grafana(root,port,'ds/query',{'queries':[model],'from':str((when-60)*1000),
                                        'to':str(when*1000)})['results']['A']
    require(result.get('status')==200 and not result.get('error'),'Prometheus query failed')
    rows=[]
    for frame in result['frames']:
        fields=frame['schema']['fields']
        values=frame['data']['values']
        if not fields and not values:
            continue
        require(len(fields)==len(values)==2 and all(len(series)==1 for series in values),
                'Expected one instant sample per time series')
        rows.append(dict(metric=fields[1].get('labels',{}),value=[values[0][0],str(values[1][0])]))
    return rows


def interruption(runtime, spec):
    """Controlled identity outage in the named local synthetic project."""
    root,port=runtime.root,runtime.port
    metric='ALERTS{alertname="VerityIdentityUnavailable",alertstate="firing"}'
    def await_state(firing):
        start=time.monotonic()
        while time.monotonic()-start<135:
            observed=bool(query(root,port,metric))
            if observed==firing:
                print('Identity alert', 'fired' if firing else 'cleared',
                      'after',round(time.monotonic()-start,1),'s polling',flush=True)
                return
            time.sleep(4)
        raise RuntimeError('Identity alert did not transition')
    runtime.ready(spec)
    require(not query(root,port,metric),'Existing identity incident')
    runtime.stop('idp')
    try:
        await_state(True)
        require(len(query(root,port,'up{job="verity"} == 1'))==2,'Lost an API during the identity interruption')
    finally:
        runtime.compose('start','idp')
    runtime.ready(spec)
    await_state(False)


def monitor(root,port,*,v2=False):
    dashboard=grafana(root,port,'dashboards/uid/verity-operations')['dashboard']
    require(len(dashboard['panels'])==8,'Missing operations panels')
    targets={r['metric']['instance'] for r in query(root,port,'up == 1')}
    require(targets=={'api:8080','peer:8080','idp:9000'},'Waiting for healthy API and Keycloak scrapes')
    require(len(query(root,port,'verity_queue_snapshot_up{job="verity"} == 1'))==2,
            'Waiting for queue data from both instances')
    require(query(root,port,'jvm_memory_used_bytes{job="verity-identity"}'),'Waiting for identity JVM data')
    if v2:
        expressions={t['expr'] for panel in dashboard['panels'] for t in panel['targets']}
        for metric in ('verity_queue_oldest_pending_seconds','verity_queue_lock_deferred'):
            require(metric in expressions,'Missing dashboard query '+metric)
            rows=query(root,port,metric+'{job="verity"} >= 0')
            require({r['metric']['instance'] for r in rows}=={'api:8080','peer:8080'},
                    'Waiting for both V2 instances to report '+metric)
        print('Verified both V2 backlog and contention series')
    print('Verified eight dashboard panels, both API queues and identity metrics')


def history(root,port,continuity,reference=None):
    """Compare original scrape timestamps at a fixed historical evaluation time."""
    when=int(time.time()) if reference is None else int(reference)
    path=root/f'scrapes-{when}.json'
    # A comparison inside timestamp() creates a new vector stamped with
    # evaluation time. Select the raw timestamps before filtering instead.
    rows=query(root,port,'timestamp(up) and (up == 1)',when)
    samples={row['metric']['instance']:row['value'][1] for row in rows}
    require(set(samples)=={'api:8080','peer:8080','idp:9000'} and
            all(0<=when-float(t)<45 for t in samples.values()),
            'Missing or stale historical scrape sample')
    state = dict(format=2,samples=samples,continuity=continuity)
    if reference is None:
        with path.open('x') as out:
            json.dump(state,out,sort_keys=True)
        print('Recorded continuity mark',when)
    else:
        before=json.loads(path.read_bytes())
        require(before.get('format')==2,'Legacy mark only covered availability. Run mark again.')
        require(samples==before['samples'],'Scrape history changed')
        print('Reproduced three historical scrapes',when)
        if 'continuity' in before:
            for name,value in state['continuity'].items():
                require(value==before['continuity'][name],'Continuity mismatch in '+name)
            print('Preserved volumes, private file set, identities, grants, receipts, postings and ownership')
