#Requires -Version 7.2
[CmdletBinding()]
param(
    [ValidatePattern('^sha256:[a-f0-9]{64}$')][string]$DatabaseImage,
    [Parameter(Mandatory)][ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [ValidateRange(1024,65535)][int]$HttpPort = 58167,
    [ValidateRange(1024,65535)][int]$OidcPort,
    [ValidateRange(1024,65535)][int]$PeerPort,
    [switch]$Staging,
    [ValidatePattern('^[a-f0-9]{40}$')][string]$ReleaseRevision,
    [ValidatePattern('^sha256:[a-f0-9]{64}$')][string]$ReleaseImage,
    [string]$Distro = 'FedoraLinux-42'
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
$project = 'verity-console-' + [guid]::NewGuid().ToString('N').Substring(0,10)
$run = ".local/$project"
$passwords = @('VERITY_BOOTSTRAP_PASSWORD','VERITY_MIGRATION_PASSWORD','VERITY_DB_PASSWORD',
    'VERITY_INGEST_PASSWORD','VERITY_AUDIT_PASSWORD','VERITY_ANALYST_PASSWORD','VERITY_REVIEWER_PASSWORD',
    'VERITY_SECOND_AUDIT_PASSWORD','VERITY_ADMIN_PASSWORD')
$options = $passwords + @('VERITY_CONSOLE_ENABLED','VERITY_HTTP_PORT','VERITY_REQUIRE_SIGNED_INGEST',
    'VERITY_SIGNING_KEYS','VERITY_CONSOLE_TEST_CONTAINER','VERITY_CONSOLE_TEST_DISTRO','VERITY_CONSOLE_TEST_PROJECT',
    'VERITY_FIXTURE_OIDC_USERS','VERITY_FIXTURE_TLS_PASS','VERITY_FIXTURE_PEER_URL')
$previous = @{}
$secretRoot = $null
$wslKeepalive = $null
foreach ($name in $options + 'WSLENV') { $previous[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
function Invoke-ConsoleCompose {
    $files = @('-f', 'compose.yml', '-f', "$run/network.yml")
    if ($Staging) { $files += @('-f', 'compose.staging.yml') }
    if ($secretRoot) { $files += @('-f', "$run/file-credentials.yml") }
    if ($ReleaseRevision) { $files += @('-f', "$run/release.yml") }
    wsl -d $Distro -- docker compose -p $project @files @args
    if ($LASTEXITCODE) { throw "Compose failed for $project" }
}
try {
    if ($DatabaseImage -and !$ReleaseRevision) { throw 'Database override requires a pinned release' }
    if ([bool]$ReleaseRevision -ne [bool]$ReleaseImage) { throw 'Provide both release revision and image ID' }
    New-Item -ItemType Directory -Path $run | Out-Null
    if ($ReleaseRevision) {
        $tag = 'verity-local:' + $ReleaseRevision.Substring(0,7)
        $info = (wsl -d $Distro -- docker image inspect $tag | ConvertFrom-Json)[0]
        if ($LASTEXITCODE -or $info.Id -cne $ReleaseImage -or
            $info.Config.Labels.'org.opencontainers.image.revision' -cne $ReleaseRevision) {
            throw 'Release identity mismatch'
        }
        $releaseServices = @('migrate','api','worker')
        if ($PeerPort) { $releaseServices += 'api-peer' }
        'services:' | Set-Content "$run/release.yml"
        if ($DatabaseImage) {
            Add-Content "$run/release.yml" "  db:`n    image: $DatabaseImage`n    pull_policy: never"
        }
        foreach ($service in $releaseServices) {
            "  ${service}: {image: '$tag', pull_policy: never}" | Add-Content "$run/release.yml"
        }
    }
    foreach ($name in $passwords) { [Environment]::SetEnvironmentVariable($name,[guid]::NewGuid().ToString('N'),'Process') }
    $env:VERITY_CONSOLE_ENABLED = 'true'
    $env:VERITY_REQUIRE_SIGNED_INGEST = 'false'
    $env:VERITY_HTTP_PORT = "$HttpPort"
    $demoKey = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $otherKey = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $env:VERITY_SIGNING_KEYS = "console-bank:demo-merchant-01:BANK:${demoKey};other-bank:demo-merchant-02:BANK:${otherKey}"
    $env:VERITY_CONSOLE_TEST_CONTAINER = "$project-db-1"
    $env:VERITY_CONSOLE_TEST_DISTRO = $Distro
    $env:VERITY_CONSOLE_TEST_PROJECT = $project
    $env:WSLENV = (@($previous.WSLENV) + $options | Where-Object { $_ }) -join ':'
    @"
networks:
  default:
    ipam:
      config:
        - subnet: $NetworkSubnet
"@ | Set-Content -LiteralPath "$run/network.yml"
    if ($OidcPort) {
        $scheme = if ($PeerPort) { 'https' } else { 'http' }
        $issuer = "${scheme}://127.0.0.1:$OidcPort/realms/verity"
        $consoleOrigin = "${scheme}://127.0.0.1:$HttpPort"
        $wrap = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
        $newWrap = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
        $backchannel = 'http://idp:8080/realms/verity/protocol/openid-connect'
        $actors = @(
            @{name='operator-analyst'; tenant='demo-merchant-01'; role='ANALYST'},
            @{name='operator-reviewer'; tenant='demo-merchant-01'; role='REVIEWER'},
            @{name='foreign-reviewer'; tenant='demo-merchant-02'; role='REVIEWER'},
            @{name='operator-admin'; tenant='demo-merchant-01'; role='ADMIN'},
            @{name='ungranted'; tenant=''; role=''}
        )
        foreach ($actor in $actors) {
            $actor.subject = [guid]::NewGuid().ToString()
            $actor.password = [guid]::NewGuid().ToString('N')
            $actor.otp = [guid]::NewGuid().ToString('N').Substring(0,20)
        }
        $env:VERITY_FIXTURE_OIDC_USERS = ConvertTo-Json -InputObject $actors -Compress
        $realm = @{
            realm='verity'; enabled=$true; sslRequired='none'
            clients=@(@{clientId='verity-console'; protocol='openid-connect'; enabled=$true; publicClient=$true
                standardFlowEnabled=$true; directAccessGrantsEnabled=$false
                redirectUris=@("$consoleOrigin/login/oauth2/code/operator")
                attributes=@{'pkce.code.challenge.method'='S256'; 'post.logout.redirect.uris'="$consoleOrigin/console/index.html";
                    'default.acr.values'= $(if ($PeerPort) {'2'} else {'1'})}})
            users=@(foreach($actor in $actors) {
                $credentials = @(@{type='password'; value=$actor.password; temporary=$false})
                if ($PeerPort) {
                    $credentials += @{type='otp'; userLabel='Synthetic authenticator';
                        secretData=(ConvertTo-Json -InputObject @{value=$actor.otp} -Compress);
                        credentialData='{"subType":"totp","digits":6,"counter":0,"period":30,"algorithm":"HmacSHA1"}'}
                }
                @{id=$actor.subject; username=$actor.name; enabled=$true; firstName='Synthetic'; lastName='Operator'
                    email=($actor.name+'@example.test'); emailVerified=$true
                    credentials=$credentials}
            })
        }
        if ($PeerPort) {
            $realm.browserFlow = 'verity assurance'
            $realm.authenticatorConfig = @(
                @{alias='password-level';config=@{'loa-condition-level'='1';'loa-max-age'='36000'}},
                @{alias='otp-level';config=@{'loa-condition-level'='2';'loa-max-age'='0'}}
            )
            $realm.authenticationFlows = @(
                @{alias='verity assurance';providerId='basic-flow';topLevel=$true;builtIn=$false;authenticationExecutions=@(
                    @{authenticator='auth-cookie';requirement='ALTERNATIVE';priority=10},
                    @{flowAlias='verity forms';authenticatorFlow=$true;requirement='ALTERNATIVE';priority=20})},
                @{alias='verity forms';providerId='basic-flow';topLevel=$false;builtIn=$false;authenticationExecutions=@(
                    @{flowAlias='verity password';authenticatorFlow=$true;requirement='CONDITIONAL';priority=10},
                    @{flowAlias='verity otp';authenticatorFlow=$true;requirement='CONDITIONAL';priority=20})},
                @{alias='verity password';providerId='basic-flow';topLevel=$false;builtIn=$false;authenticationExecutions=@(
                    @{authenticator='conditional-level-of-authentication';authenticatorConfig='password-level';requirement='REQUIRED';priority=10},
                    @{authenticator='auth-username-password-form';requirement='REQUIRED';priority=20})},
                @{alias='verity otp';providerId='basic-flow';topLevel=$false;builtIn=$false;authenticationExecutions=@(
                    @{authenticator='conditional-level-of-authentication';authenticatorConfig='otp-level';requirement='REQUIRED';priority=10},
                    @{authenticator='auth-otp-form';requirement='REQUIRED';priority=20})}
            )
            $env:VERITY_FIXTURE_TLS_PASS = [guid]::NewGuid().ToString('N')
            $env:VERITY_FIXTURE_PEER_URL = "https://127.0.0.1:$PeerPort"
            $keytool = if ($env:JAVA_HOME) { "$env:JAVA_HOME/bin/keytool.exe" } else { 'keytool.exe' }
            & $keytool -genkeypair -alias fixture -keyalg RSA -keysize 2048 -validity 2 -dname 'CN=127.0.0.1' -ext 'SAN=IP:127.0.0.1' -storetype PKCS12 -keystore "$run/https.p12" -storepass:env VERITY_FIXTURE_TLS_PASS *> "$run/tls.log"
            if ($LASTEXITCODE) { throw 'TLS fixture generation failed' }
            & $keytool -exportcert -rfc -alias fixture -keystore "$run/https.p12" -storepass:env VERITY_FIXTURE_TLS_PASS -file "$run/https.pem" >> "$run/tls.log" 2>&1
            if ($LASTEXITCODE) { throw 'TLS fixture certificate export failed' }
        }
        $realm | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath "$run/verity-realm.json"
        $idpTarget = if ($PeerPort) { 8443 } else { 8080 }
        $tlsOption = if ($PeerPort) { ', "--https-key-store-file=/fixture/https.p12", "--https-key-store-password=${VERITY_FIXTURE_TLS_PASS}"' } else { '' }
        $fileCredentials = $Staging -and $PeerPort
        @"
services:
  idp:
    image: quay.io/keycloak/keycloak:26.8.2@sha256:b12c63c23040beff917078db3d32acfefae21383dc96362cd4b47dd7a9e3ec43
    command: ["start-dev", "--import-realm", "--hostname=${scheme}://127.0.0.1:$OidcPort"$tlsOption]
    environment:
      JAVA_OPTS_KC_HEAP: "-Xms128m -Xmx512m"
    ports:
      - "127.0.0.1:${OidcPort}:$idpTarget"
    volumes:
      - ./$run/verity-realm.json:/opt/keycloak/data/import/verity-realm.json:ro
      - ./${run}:/fixture:ro
  api:
    environment: &fixture_oidc
      VERITY_SOURCE_KEY_WRAP: "$(if (!$fileCredentials) { $wrap })"
      VERITY_OIDC_ENABLED: "true"
      VERITY_OIDC_ISSUER: "$issuer"
      VERITY_OIDC_AUTHORIZATION_URI: "$issuer/protocol/openid-connect/auth"
      VERITY_OIDC_TOKEN_URI: "$backchannel/token"
      VERITY_OIDC_JWK_URI: "$backchannel/certs"
      VERITY_OIDC_CLIENT_ID: "verity-console"
      VERITY_OIDC_LOGOUT_URI: "$issuer/protocol/openid-connect/logout"
"@ | Add-Content -LiteralPath "$run/network.yml"
        if ($PeerPort) {
            $peerHardening = if ($Staging) { '    extends: {file: compose.staging.yml, service: api}' } else { '' }
            @"
      VERITY_OIDC_PRIVILEGED_ACR: "2"
      VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID: "next"
      VERITY_SOURCE_KEY_WRAP_PREVIOUS: "$(if (!$fileCredentials) { $newWrap })"
      VERITY_SESSION_COOKIE_SECURE: "true"
      SERVER_SSL_ENABLED: "true"
      SERVER_SSL_KEY_STORE: "file:/fixture/https.p12"
      SERVER_SSL_KEY_STORE_PASSWORD: "$(if (!$fileCredentials) { $env:VERITY_FIXTURE_TLS_PASS })"
    volumes:
      - ./$run/https.p12:/fixture/https.p12:ro
  api-peer:
$peerHardening
    build: .
    environment:
      <<: *fixture_oidc
      VERITY_JDBC_URL: jdbc:postgresql://db:5432/verity
      VERITY_DB_PASSWORD: "$(if (!$fileCredentials) { $env:VERITY_DB_PASSWORD })"
      VERITY_INGEST_PASSWORD: "$(if (!$fileCredentials) { $env:VERITY_INGEST_PASSWORD })"
      VERITY_AUDIT_PASSWORD: "$(if (!$fileCredentials) { $env:VERITY_AUDIT_PASSWORD })"
      VERITY_SIGNING_KEYS: "$(if (!$fileCredentials) { $env:VERITY_SIGNING_KEYS })"
      VERITY_CONSOLE_ENABLED: "true"
      VERITY_SOURCE_KEY_WRAP: "$(if (!$fileCredentials) { $newWrap })"
      VERITY_SOURCE_KEY_WRAP_ID: "next"
      VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID: "legacy"
      VERITY_SOURCE_KEY_WRAP_PREVIOUS: "$(if (!$fileCredentials) { $wrap })"
      SERVER_ADDRESS: "0.0.0.0"
    volumes:
      - ./$run/https.p12:/fixture/https.p12:ro
    ports:
      - "127.0.0.1:${PeerPort}:8080"
    depends_on:
      migrate:
        condition: service_completed_successfully
"@ | Add-Content -LiteralPath "$run/network.yml"
            if ($Staging) {
                $common = @{
                    VERITY_DB_PASSWORD=$env:VERITY_DB_PASSWORD
                    VERITY_INGEST_PASSWORD=$env:VERITY_INGEST_PASSWORD
                    VERITY_AUDIT_PASSWORD=$env:VERITY_AUDIT_PASSWORD
                    VERITY_SIGNING_KEYS=$env:VERITY_SIGNING_KEYS
                    SERVER_SSL_KEY_STORE_PASSWORD=$env:VERITY_FIXTURE_TLS_PASS
                }
                $first = $common.Clone()
                $second = $common.Clone()
                $first.VERITY_SOURCE_KEY_WRAP = $wrap
                $first.VERITY_SOURCE_KEY_WRAP_PREVIOUS = $newWrap
                $second.VERITY_SOURCE_KEY_WRAP = $newWrap
                $second.VERITY_SOURCE_KEY_WRAP_PREVIOUS = $wrap
                $secretRoot = @{ api=$first; 'api-peer'=$second } | ConvertTo-Json -Compress |
                    wsl -d $Distro -- python3 -c 'import json, pathlib, sys, tempfile; root=pathlib.Path(tempfile.mkdtemp(prefix="verity-console-secrets-")); data=json.load(sys.stdin); [(p.mkdir(), [(f.write_text(v),f.chmod(0o444)) for k,v in keys.items() if (f:=p/("server.ssl.key-store-password" if k=="SERVER_SSL_KEY_STORE_PASSWORD" else k))]) for service,keys in data.items() if (p:=root/service)]; print(root)'
                if ($LASTEXITCODE -or $secretRoot -notmatch '^/tmp/verity-console-secrets-[a-z0-9_]+$') {
                    throw 'Could not prepare private staging credentials'
                }
                $lines = @('services:')
                foreach ($service in 'api', 'api-peer') {
                    $primary = $service -eq 'api'
                    $active = if ($primary) { 'legacy' } else { 'next' }
                    $previousId = if ($primary) { 'next' } else { 'legacy' }
                    $lines += @"
  ${service}:
    environment: !override
      SPRING_CONFIG_IMPORT: "configtree:/run/verity-secrets/"
      VERITY_JDBC_URL: "jdbc:postgresql://db:5432/verity"
      VERITY_CONSOLE_ENABLED: "true"
      VERITY_OIDC_ENABLED: "true"
      VERITY_OIDC_ISSUER: "$issuer"
      VERITY_OIDC_AUTHORIZATION_URI: "$issuer/protocol/openid-connect/auth"
      VERITY_OIDC_TOKEN_URI: "$backchannel/token"
      VERITY_OIDC_JWK_URI: "$backchannel/certs"
      VERITY_OIDC_CLIENT_ID: "verity-console"
      VERITY_OIDC_LOGOUT_URI: "$issuer/protocol/openid-connect/logout"
      VERITY_OIDC_PRIVILEGED_ACR: "2"
      VERITY_SESSION_COOKIE_SECURE: "true"
      VERITY_SOURCE_KEY_WRAP_ID: "$active"
      VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID: "$previousId"
      SERVER_ADDRESS: "0.0.0.0"
      SERVER_SSL_ENABLED: "true"
      SERVER_SSL_KEY_STORE: "file:/fixture/https.p12"
"@
                    $lines += @('    volumes:', "      - ${secretRoot}/${service}:/run/verity-secrets:ro")
                }
                $lines | Set-Content -LiteralPath "$run/file-credentials.yml"
            }
        }
    }
    "Evidence: $run"
    # WSL can stop systemd services while the Windows browser is the only active client.
    $keepaliveStart = [Diagnostics.ProcessStartInfo]::new('wsl.exe')
    foreach ($argument in '-d', $Distro, '--', 'cat') { $keepaliveStart.ArgumentList.Add($argument) }
    $keepaliveStart.UseShellExecute = $false
    $keepaliveStart.CreateNoWindow = $true
    $keepaliveStart.RedirectStandardInput = $true
    $wslKeepalive = [Diagnostics.Process]::Start($keepaliveStart)
    Invoke-ConsoleCompose config --quiet *> "$run/config.log"
    'Compose accepted the fixture configuration' | Tee-Object "$run/phases.txt"
    if ($ReleaseRevision) {
        Invoke-ConsoleCompose up -d --no-build --pull never --wait *> "$run/compose.log"
        foreach ($service in $releaseServices) {
            $actual = wsl -d $Distro -- docker inspect --format '{{.Image}}' "$project-$service-1"
            if ($LASTEXITCODE -or $actual -cne $ReleaseImage) { throw "Wrong image for $service" }
            "$service|$actual" | Tee-Object "$run/release-images.txt" -Append
        }
    } else {
        Invoke-ConsoleCompose up -d --build --wait *> "$run/compose.log"
    }
    if ($DatabaseImage) {
        $actualDb = wsl -d $Distro -- docker inspect --format '{{.Image}}' "$project-db-1"
        if ($LASTEXITCODE -or $actualDb -cne $DatabaseImage) { throw 'Database image mismatch' }
        "db|$actualDb" | Tee-Object "$run/database-image.txt"
    }
    'Compose services are ready' | Tee-Object -FilePath "$run/phases.txt" -Append
    if ($Staging) {
        $services = @('migrate', 'api', 'worker')
        if ($PeerPort) { $services += 'api-peer' }
        foreach ($service in $services) {
            $container = wsl -d $Distro -- docker inspect --format '{{.Config.User}}|{{.HostConfig.ReadonlyRootfs}}|{{json .HostConfig.CapDrop}}|{{json .HostConfig.SecurityOpt}}|{{index .HostConfig.Tmpfs "/tmp"}}' "$project-$service-1"
            if ($LASTEXITCODE -or $container -ne '10001:10001|true|["ALL"]|["no-new-privileges:true"]|rw,noexec,nosuid,nodev,size=64m,mode=1777') {
                throw "Unexpected staging controls for $service"
            }
            "$service|$container" | Tee-Object -FilePath "$run/container-controls.txt" -Append
        }
        if ($secretRoot) {
            foreach ($service in 'api', 'api-peer') {
                $container = "$project-$service-1"
                $mount = wsl -d $Distro -- docker inspect --format '{{range .Mounts}}{{if eq .Destination "/run/verity-secrets"}}{{.RW}}{{end}}{{end}}' $container
                if ($LASTEXITCODE -or $mount -ne 'false') { throw "Credential mount is not read-only for $service" }
                $keys = wsl -d $Distro -- docker inspect --format '{{range .Config.Env}}{{println (index (split . "=") 0)}}{{end}}' $container
                if ($LASTEXITCODE -or @($keys | Where-Object { $_ -in $first.Keys }).Count) { throw "Credential environment leakage for $service" }
                "$service|file_credentials|0" | Tee-Object -FilePath "$run/credential-controls.txt" -Append
            }
        }
    }
    $url = if ($PeerPort) { $consoleOrigin } else { "http://127.0.0.1:$HttpPort" }
    $ready = $false
    for ($i=0; $i -lt 45; $i++) {
        try { $ready = (Invoke-RestMethod "$url/actuator/health" -TimeoutSec 2 -SkipCertificateCheck:$([bool]$PeerPort)).status -eq 'UP' } catch {}
        if ($ready) { break }
        Start-Sleep -Seconds 1
    }
    if (!$ready) { throw 'Console API is unavailable' }
    if ($OidcPort) {
        $providerReady = $false
        for ($i=0; $i -lt 45; $i++) {
            try {
                $providerReady = (Invoke-RestMethod "$issuer/.well-known/openid-configuration" -TimeoutSec 2 -SkipCertificateCheck:$([bool]$PeerPort)).issuer -eq $issuer
            } catch {}
            if ($providerReady) { break }
            Start-Sleep 1
        }
        if (!$providerReady) { throw 'Local OIDC provider is unavailable' }
        'API health and OIDC discovery passed' | Tee-Object -FilePath "$run/phases.txt" -Append
        $actors | Where-Object { $_.role -and $_.name -ne 'ungranted' } | ForEach-Object {
            "INSERT INTO operator_grants(issuer,subject,tenant_id,role,granted_by) VALUES ('$issuer','$($_.subject)','$($_.tenant)','$($_.role)','fixture-bootstrap');"
        } | wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
        if ($LASTEXITCODE) { throw 'OIDC grant fixture failed' }
        'PostgreSQL operator grants seeded' | Tee-Object -FilePath "$run/phases.txt" -Append
        if ($wslKeepalive.HasExited) { throw 'WSL lifetime process exited before browser verification' }
        node verify/operator-oidc-browser.cjs $url $run
    } else {
        if ($wslKeepalive.HasExited) { throw 'WSL lifetime process exited before browser verification' }
        node verify/console-browser.cjs $url $run
    }
    if ($LASTEXITCODE) { throw 'Browser workflow failed' }
    'Browser workflow passed' | Tee-Object -FilePath "$run/phases.txt" -Append
    $counts = Get-Content verify/invariants.sql -Raw |
        wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
    if ($LASTEXITCODE -or @($counts).Count -ne 8 -or @($counts | Where-Object { $_ -notmatch '\|0$' }).Count) {
        throw 'PostgreSQL invariants failed'
    }
    $counts | Tee-Object "$run/sql-invariants.txt"
    if ($OidcPort) {
        $oidcCounts = Get-Content verify/oidc-invariants.sql -Raw |
            wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
        if ($LASTEXITCODE -or @($oidcCounts).Count -ne 6 -or @($oidcCounts | Where-Object { $_ -notmatch '\|0$' }).Count) {
            throw 'PostgreSQL OIDC fixture invariants failed'
        }
        $oidcCounts | Tee-Object "$run/oidc-invariants.txt"
        if ($PeerPort) {
            $rotation = @'
SELECT count(*) FROM source_key_rewraps
WHERE previous_key_id='legacy' AND wrapping_key_id='next';
SELECT count(*) FROM provisioned_source_keys WHERE wrapping_key_id='legacy';
'@ | wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
            if ($LASTEXITCODE -or ($rotation -join ',') -ne '2,0') { throw 'Wrapping-key database evidence differs' }
            'rewrap_audited|0', 'old_ciphertext_remaining|0' | Tee-Object "$run/rewrap-invariants.txt"
        }
    }
} catch {
    if (Test-Path -LiteralPath $run) {
        "Failed at script line $($_.InvocationInfo.ScriptLineNumber) ($($_.Exception.GetType().Name))" |
            Add-Content -LiteralPath "$run/phases.txt"
    }
    throw
} finally {
    if (Test-Path "$run/network.yml") {
        try { Invoke-ConsoleCompose stop *> "$run/stop.log" } catch { Write-Warning $_ }
    }
    if ($secretRoot -match '^/tmp/verity-console-secrets-[a-z0-9_]+$') {
        wsl -d $Distro -- python3 -c 'from pathlib import Path; import shutil, sys; path=Path(sys.argv[1]); shutil.rmtree(path) if path.exists() else None' $secretRoot
        Remove-Item -LiteralPath "$run/verity-realm.json","$run/https.p12" -ErrorAction SilentlyContinue
    }
    if ($wslKeepalive) {
        $wslKeepalive.StandardInput.Close()
        if (!$wslKeepalive.WaitForExit(5000)) { $wslKeepalive.Kill() }
        $wslKeepalive.Dispose()
    }
    foreach ($name in $options + 'WSLENV') { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
    Pop-Location
}
