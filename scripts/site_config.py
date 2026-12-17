"""Generate private files only below a per-site Linux directory."""
import base64
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import uuid

REPO = Path(__file__).resolve().parents[1]
V2 = 'f474653d771c37c63e9aa036ed363a9fa93afe9d'
V21 = 'd08752a3392787b9a8990030877f551ee0927957'
V2_REVISIONS = (V2, V21)
CURRENT = 'a963029569ceab2876c5d3e03f8fcd8d977dca9e'
OLD = '3630245de3f773c0ed251a48c5421bb66f04a205'
LEGACY = 'fa79a57903805060b926f9da59424b091baf7d2f'
IMAGES = json.loads((REPO/'docs/evidence/3630245-local.json').read_bytes())['images']
APPS = {
    V21: 'sha256:1c948d7f81d39cc25c018b4cc0c24f23c49d54f765d87abf2078c2cc4c52cce7',
    V2: 'sha256:e630398376d45cad77816925c5715f5b841009be6db6eb2e381cea75a9367582',
    CURRENT: 'sha256:b81f10ac488aa25d6cc3139c28a7f4c40e80f02e57e1e2c792cb6cb1af861433',
    OLD: IMAGES['api'],
    LEGACY: 'sha256:0b60925325408e19e6d92e79e110965f5fbc193cf90b3e60727a18c7aa478f03',
}
PG21 = 'sha256:615d208f870793830d88c44b88fd39bf1aefc169857f373aba8cb688e8abf6b4'
KC21 = 'quay.io/keycloak/keycloak:26.8.3@sha256:d4b6ba7b426d96b94d4b47d631d6eaa435c86a4857785491522aec92c51bc222'
KC = 'quay.io/keycloak/keycloak:26.8.2@sha256:b12c63c23040beff917078db3d32acfefae21383dc96362cd4b47dd7a9e3ec43'


def write(path, value):
    with path.open('x') as f:
        f.write(value)
    path.chmod(0o444)


def key():
    return base64.b64encode(secrets.token_bytes(32)).decode()


def realm(port, people):
    origin = f'https://127.0.0.1:{port}'
    flows = []
    configs = []
    for level, name, auth in [(1,'password','auth-username-password-form'),(2,'otp','auth-otp-form')]:
        configs.append(dict(alias=name, config={'loa-condition-level':str(level),'loa-max-age':'0'}))
        flows.append((name, [dict(authenticator='conditional-level-of-authentication',
                                  authenticatorConfig=name, requirement='REQUIRED', priority=10),
                             dict(authenticator=auth, requirement='REQUIRED', priority=20)]))
    flows += [('forms', [dict(flowAlias=name, authenticatorFlow=True, requirement='CONDITIONAL',
                             priority=i) for i,name in enumerate(['password','otp'],10)]),
              ('assurance',[dict(authenticator='auth-cookie', requirement='ALTERNATIVE', priority=10),
                            dict(flowAlias='forms', authenticatorFlow=True, requirement='ALTERNATIVE',priority=20)])]
    users = []
    for person in people:
        name = person['name']
        users.append(dict(id=person['subject'],username=name,enabled=True,firstName='Local',lastName='Operator',
                          email=name+'@example.test',emailVerified=True,credentials=[
            dict(type='password',value=person['password'],temporary=False),
            dict(type='otp',userLabel='Local TOTP',secretData=json.dumps(dict(value=person['otp'])),
                 credentialData=json.dumps(dict(subType='totp',digits=6,counter=0,period=30,algorithm='HmacSHA1')))]))
    return dict(realm='verity',enabled=True,sslRequired='all',browserFlow='assurance',
                authenticatorConfig=configs, authenticationFlows=[
                    dict(alias=n,providerId='basic-flow',topLevel=n=='assurance',builtIn=False,
                         authenticationExecutions=steps) for n,steps in flows],
                users=users,clients=[dict(clientId='verity-console',protocol='openid-connect',enabled=True,
                    publicClient=True,standardFlowEnabled=True,directAccessGrantsEnabled=False,
                    fullScopeAllowed=False,
                    redirectUris=[origin+'/login/oauth2/code/operator'],
                    attributes={'pkce.code.challenge.method':'S256','default.acr.values':'2',
                                'post.logout.redirect.uris':origin+'/console/index.html'})])


def supplied_tls(source):
    source = Path(source)
    if (source.resolve() != source or source.is_relative_to(REPO)
            or source.stat().st_uid != os.getuid() or source.stat().st_mode & 0o077):
        raise RuntimeError('Use a private, owned absolute Linux directory outside the repository')
    files = {}
    for name in ('ca.crt','server.crt','server.key'):
        path = source/name
        if (path.is_symlink() or not path.is_file() or path.stat().st_uid != os.getuid()
                or path.stat().st_mode & (0o077 if name == 'server.key' else 0o022)):
            raise RuntimeError('Check ownership and private permissions on supplied '+name)
        data = path.read_bytes()
        if name.endswith('.crt') and not re.fullmatch(
                rb'-----BEGIN CERTIFICATE-----\s+[A-Za-z0-9+/=\s]+-----END CERTIFICATE-----\s*',data):
            raise RuntimeError('Supply exactly one PEM certificate in '+name)
        files[name] = data
    return files


def tls(folder, supplied=None):
    folder.mkdir(mode=0o700)
    if supplied:
        for name,data in supplied_tls(supplied).items():
            (folder/name).write_bytes(data)
    (folder/'password').write_text(secrets.token_hex(24))
    generate = '' if supplied else """
openssl req -x509 -newkey rsa:3072 -nodes -days 730 -addext 'basicConstraints=critical,CA:TRUE' -addext 'keyUsage=critical,keyCertSign,cRLSign' -subj /CN=Verity-Local -keyout ca.key -out ca.crt
openssl req -newkey rsa:3072 -nodes -subj /CN=127.0.0.1 -keyout server.key -out server.csr
echo 'authorityKeyIdentifier=keyid
subjectKeyIdentifier=hash
basicConstraints=critical,CA:FALSE
subjectAltName=IP:127.0.0.1,DNS:idp,DNS:api,DNS:peer' > ext
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 180 -extfile ext -out server.crt
"""
    result = subprocess.run(['docker','run','--pull=never','--network','none','--user',f'{os.getuid()}:{os.getgid()}',
                    '-v',f'{folder}:/cert','-w','/cert','--entrypoint','sh',IMAGES['api'],'-ec',
                    generate+"""
verify_name() {
    openssl verify -no-CApath -no-CAstore -CAfile ca.crt -purpose sslserver "$@" server.crt
}
verify_name -verify_ip 127.0.0.1
for name in idp api peer; do verify_name -verify_hostname "$name"; done
openssl pkcs12 -export -inkey server.key -in server.crt -certfile ca.crt -passin pass: -passout file:password -out web.p12
keytool -importcert -noprompt -file ca.crt -keystore trust.p12 -storepass changeit -storetype PKCS12
"""],capture_output=True,timeout=90)
    if result.returncode:
        raise RuntimeError('TLS preparation failed. Check image, PEM chain, key pair, server purpose, dates and names.')
    for name in ('ca.key','password'):
        if (folder/name).exists():
            (folder/name).chmod(0o600)
    for name in ('server.key','server.crt','ca.crt','web.p12','trust.p12'):
        (folder/name).chmod(0o444)


def initialize(root,port,supplied=None):
    s = root/'secrets'
    s.mkdir()
    for sub in ('api','migration','worker','db','identitydb','idp'):
        (s/sub).mkdir(mode=0o755)
        (s/sub).chmod(0o755)
    for sub in ('db','identitydb'):
        write(s/sub/'bootstrap',secrets.token_hex(24))
    dbpass = secrets.token_hex(24)
    for sub in ('api','migration','db','worker'):
        write(s/sub/'VERITY_DB_PASSWORD',dbpass)
    migration = secrets.token_hex(24)
    for sub in ('db','migration'):
        write(s/sub/'VERITY_MIGRATION_PASSWORD',migration)
    for name in ('AUDIT_PASSWORD','MONITOR_PASSWORD','INGEST_PASSWORD'):
        write(s/'api'/('VERITY_'+name),secrets.token_hex(24))
    write(s/'api/VERITY_SOURCE_KEY_WRAP',key())
    write(s/'api/VERITY_SIGNING_KEYS',';'.join(f'site-{k.lower()}:demo-merchant-01:{k}:{key()}'
                                               for k in ('BANK','MERCHANT','PROCESSOR')))
    write(s/'grafana',secrets.token_hex(24))
    identity = secrets.token_hex(24)
    write(s/'identitydb/password',identity)
    write(s/'idp/password',identity)
    write(s/'idp/admin',secrets.token_hex(24))
    write(s/'identitydb/init.sh',"""set -eu
psql -U postgres -d keycloak -v ON_ERROR_STOP=1 -v pwd="$(cat /init/password)" <<'SQL'
CREATE ROLE keycloak LOGIN PASSWORD :'pwd';
ALTER DATABASE keycloak OWNER TO keycloak;
REVOKE ALL ON DATABASE keycloak FROM PUBLIC;
SQL
""")
    write(s/'db/init.sh','VERITY_DB_PASSWORD=$(cat /init/VERITY_DB_PASSWORD)\nVERITY_MIGRATION_PASSWORD=$(cat /init/VERITY_MIGRATION_PASSWORD)\n'+(REPO/'infra/init-db.sh').read_text())
    people=[dict(name='operator-'+role.lower(),role=role,password=secrets.token_hex(20),
                 subject=str(uuid.uuid4()),otp=secrets.token_hex(10))
            for role in ['ADMIN','ANALYST','REVIEWER','AUDITOR']]
    people.append(dict(name='second-auditor', role='AUDITOR', tenant='demo-merchant-02',
                       password=secrets.token_hex(20),subject=str(uuid.uuid4()),otp=secrets.token_hex(10)))
    (s/'people.json').write_text(json.dumps(people,indent=2))
    # Human enrollment material stays in the private site, outside all mounts.
    (s/'enrollment').mkdir(mode=0o700)
    for person in people:
        value = base64.b32encode(person['otp'].encode()).decode()
        (s/'enrollment'/person['name']).write_text(
            f"User {person['name']}\nInitial password {person['password']}\nAuthenticator setup key {value}\n")
    write(s/'realm.json',json.dumps(realm(port,people)))
    tls(s/'tls',supplied)
    write(s/'ca.crt',(s/'tls/ca.crt').read_text())
    write(s/'api/server.ssl.key-store-password',(s/'tls/password').read_text())


def profile(root,port,revision,subnet,bootstrap,platform=None):
    # A V2 application rollback must keep the upgraded identity schema and
    # database binaries. Pre-V2.1 sites have no platform marker.
    if platform is not None and (platform != 'v21' or revision not in V2_REVISIONS):
        raise ValueError('Unsupported deployment platform')
    updated = revision == V21 or platform == 'v21'
    s=root/'secrets'
    monitor=REPO/'infra/monitoring'
    issuer=f'https://127.0.0.1:{port+2}/realms/verity'
    path='/protocol/openid-connect/'
    back='https://idp:8443/realms/verity'+path
    services={}
    def add(name,image,networks,env,mounts,mem,external=None,**kw):
        service=dict(image=image,networks=networks.split(),environment=env,volumes=mounts,
                     mem_limit=mem,restart='no',pull_policy='never',
                     logging=dict(driver='json-file',options={'max-size':'8m','max-file':'3'}))
        if external:
            service['ports']=[f'127.0.0.1:{port+external[0]}:{external[1]}']
        service.update(kw)
        services[name]=service
    for name,user,database,net in [('db','verity_bootstrap','verity','finance'),('identitydb','postgres','keycloak','identity')]:
        add(name,PG21 if updated else IMAGES['db'],net,dict(POSTGRES_USER=user,POSTGRES_DB=database,
            POSTGRES_PASSWORD_FILE='/init/bootstrap'),[name+':/var/lib/postgresql',
            f'{s/name}:/init:ro',f'{s/name}/init.sh:/docker-entrypoint-initdb.d/10-site.sh:ro'],'640m',
            healthcheck=dict(test=['CMD','pg_isready','-h','127.0.0.1','-U',user,'-d',database],
                             interval='3s',timeout='3s',retries=40))
    web=[f'{s}/tls/server.crt:/web.crt:ro',f'{s}/tls/server.key:/web.key:ro']
    init=['--import-realm'] if bootstrap else []
    add('idp',KC21 if updated else KC,'identity login metrics',dict(KC_CACHE='local',KC_DB='postgres',KC_DB_USERNAME='keycloak',
        KC_DB_URL='jdbc:postgresql://identitydb:5432/keycloak',KC_HOSTNAME=f'https://127.0.0.1:{port+2}',
        KC_HTTPS_CERTIFICATE_FILE='/web.crt',KC_HTTPS_CERTIFICATE_KEY_FILE='/web.key',
        KC_HEALTH_ENABLED='true',KC_METRICS_ENABLED='true'),
        web+[f'{s}/idp/password:/dbpass:ro']+([f'{s}/realm.json:/opt/keycloak/data/import/verity-realm.json:ro',
        f'{s}/idp/admin:/adminpass:ro'] if bootstrap else []),'1536m',(2,8443),
        entrypoint=['/bin/bash','-ec'],command=['export KC_DB_PASSWORD=$$(</dbpass); '+
            ('export KC_BOOTSTRAP_ADMIN_USERNAME=siteadmin KC_BOOTSTRAP_ADMIN_PASSWORD=$$(</adminpass); ' if bootstrap else '')+
            'exec /opt/keycloak/bin/kc.sh start --spi-sticky-session-encoder--infinispan--should-attach-route=false '
            +' '.join(init)])
    for name in ['api','peer','worker','migrate']:
        api=name in ('api','peer')
        folder='api' if api else ('migration' if name=='migrate' else 'worker')
        env=dict(VERITY_JDBC_URL='jdbc:postgresql://db:5432/verity',SPRING_CONFIG_IMPORT='configtree:/private/',
                 JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2 -Xmx384m')
        mounts=[f'{s/folder}:/private:ro']
        if api:
            env.update(VERITY_CONSOLE_ENABLED='true',VERITY_REQUIRE_SIGNED_INGEST='true',
                VERITY_CONSOLE_DASHBOARD_PORT=str(port+3),
                VERITY_OIDC_ENABLED='true',VERITY_OIDC_ISSUER=issuer,VERITY_OIDC_CLIENT_ID='verity-console',
                VERITY_OIDC_AUTHORIZATION_URI=issuer+path+'auth',VERITY_OIDC_LOGOUT_URI=issuer+path+'logout',
                VERITY_OIDC_TOKEN_URI=back+'token',VERITY_OIDC_JWK_URI=back+'certs',VERITY_OIDC_PRIVILEGED_ACR='2',
                VERITY_SESSION_COOKIE_SECURE='true',SERVER_ADDRESS='0.0.0.0',SERVER_SSL_ENABLED='true',
                SERVER_SSL_KEY_STORE='file:/web.p12',VERITY_MONITORING_ENABLED='true',
                MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE='health,prometheus')
            env['JAVA_TOOL_OPTIONS']+=' -Djavax.net.ssl.trustStore=/trust.p12 -Djavax.net.ssl.trustStorePassword=changeit'
            mounts.extend([f'{s}/tls/{f}.p12:/{f}.p12:ro' for f in ['web','trust']])
        add(name,APPS[revision],'finance login metrics' if api else 'finance',env,mounts,'768m',
            (int(name=='peer'),8080) if api else None,read_only=True,cap_drop=['ALL'],
            security_opt=['no-new-privileges:true'],tmpfs=['/tmp:rw,noexec,nosuid,nodev,size=64m,mode=1777'],
            command=[] if api else ['--spring.profiles.active='+name])
    add('prometheus',IMAGES['prometheus'],'metrics',{},['metrics:/prometheus',
        f'{monitor}/site-prometheus.yml:/etc/prometheus/verity.yml:ro',f'{s}/ca.crt:/etc/prometheus/ca.crt:ro',
        f'{monitor}/site-alerts.yml:/etc/prometheus/site-alerts.yml:ro',
        f'{monitor}/alerts.yml:/etc/prometheus/alerts.yml:ro',
        f'{s}/api/VERITY_MONITOR_PASSWORD:/etc/prometheus/verity-password:ro'],'512m',
        command=['--config.file=/etc/prometheus/verity.yml','--storage.tsdb.retention.time=2d','--storage.tsdb.retention.size=512MB'])
    add('grafana',IMAGES['grafana'],'metrics',dict(GF_SECURITY_ADMIN_PASSWORD__FILE='/adminpass',
        GF_SERVER_PROTOCOL='https',GF_SERVER_CERT_FILE='/web.crt',GF_SERVER_CERT_KEY='/web.key',
        GF_ANALYTICS_REPORTING_ENABLED='false',GF_ANALYTICS_CHECK_FOR_UPDATES='false',
        GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES='false',GF_PLUGINS_PREINSTALL_DISABLED='true',
        GF_PLUGINS_PREINSTALL_AUTO_UPDATE='false',GF_USERS_ALLOW_SIGN_UP='false'),
        web+['dashboard:/var/lib/grafana',f'{s}/grafana:/adminpass:ro',
        f'{monitor}/datasource.yml:/etc/grafana/provisioning/datasources/verity.yml:ro',
        f'{monitor}/dashboards.yml:/etc/grafana/provisioning/dashboards/verity.yml:ro',
        f'{monitor}/verity-dashboard.json:/etc/grafana/verity-dashboards/verity.json:ro'],'512m',(3,3000))
    return dict(services=services,volumes={n:{} for n in ['db','identitydb','dashboard','metrics']},
                networks={name:dict(internal=i<2,ipam=dict(config=[dict(subnet=f'10.111.{subnet+i}.0/24')]))
                          for i,name in enumerate(['finance','identity','login','metrics'])})
