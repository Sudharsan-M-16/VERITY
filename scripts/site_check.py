"""Exercise local operator login without storing cookies or tokens."""
import base64
import hashlib
import hmac
import html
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


def check(root, port, qualify=False, audit=False):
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
    actor = json.loads((s/'people.json').read_text())[3 if audit else 0]
    page = fetch(site+'/oauth2/authorization/operator')
    for fields in [dict(username=actor['name'],password=actor['password']),None]:
        form = re.search(r'<form[^>]+action="([^"]+)"',page)
        require(form,'Expected login form')
        target = html.unescape(form[1])
        require(target.startswith(idp+'/realms/verity/login-actions/'),'Unexpected login origin')
        if fields is None:
            counter_file=root/('last-check-counter-'+actor['role'])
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
    require(identity['roles']==[actor['role']] and identity['tenant']=='demo-merchant-01','Unexpected grant')
    peer=base+str(port+1)
    require(json.loads(fetch(peer+path))['username']==identity['username'],'Peer session mismatch')
    if audit:
        expected=root/'cutoff.json'
        url=site+'/api/v1/reports/integrity'
        if not expected.exists():
            with expected.open('x') as out:
                json.dump(json.loads(fetch(url)),out)
        prior=json.loads(expected.read_bytes())
        query='?'+parse.urlencode({'asOf':prior['asOf']})
        require(json.loads(fetch(url+query))==prior,'Historical integrity report changed')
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
    if not audit and (s/'api/VERITY_SOURCE_KEY_WRAP_PREVIOUS').exists():
        headers={'X-CSRF-TOKEN':identity['csrfToken']}
        version=(s/'api/VERITY_SOURCE_KEY_WRAP_ID').read_text()
        for _ in range(100):
            changed=json.loads(fetch(site+'/api/v1/admin/source-keys/rewrap?targetVersion='+parse.quote(version),{},headers))['changed']
            print('Rewrapped',changed)
            if not changed:
                break
        require(changed==0,'More keys to rewrap')
    result=fetch(site+'/api/v1/console/logout',{}, {'X-CSRF-TOKEN':identity['csrfToken']})
    require(result.startswith(idp+'/realms/verity/protocol/openid-connect/logout?'),'Logout endpoint')
    fetch(result)
    try:
        fetch(peer+path)
        raise RuntimeError('Logout did not end session')
    except error.HTTPError as exc:
        require(exc.code in (401,403),'Unexpected logout status')
    print('Verified operator login, TOTP, shared session and logout')


def monitor(root,port):
    s=root/'secrets'
    ctx=ssl.create_default_context(cafile=str(s/'ca.crt'))
    url=f'https://127.0.0.1:{port+3}/api/datasources/proxy/uid/verity-prometheus/api/v1/query?query=up'
    auth=base64.b64encode(b'admin:'+(s/'grafana').read_bytes()).decode()
    req=request.Request(url,headers={'Authorization':'Basic '+auth})
    with request.urlopen(req,context=ctx,timeout=8) as response:
        rows=json.load(response)['data']['result']
    require(any(r['metric']['job']=='verity' and r['value'][1]=='1' for r in rows),'No healthy scrape')
    print('Grafana datasource reports verity up')
