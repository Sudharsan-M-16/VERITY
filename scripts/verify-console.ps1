[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidatePattern('^[0-9.]+/[0-9]+$')][string]$NetworkSubnet,
    [ValidateRange(1024,65535)][int]$HttpPort = 58167,
    [ValidateRange(1024,65535)][int]$OidcPort,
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
    'VERITY_FIXTURE_OIDC_USERS')
$previous = @{}
foreach ($name in $options + 'WSLENV') { $previous[$name] = [Environment]::GetEnvironmentVariable($name,'Process') }
function Invoke-ConsoleCompose {
    wsl -d $Distro -- docker compose -p $project -f compose.yml -f "$run/network.yml" @args
    if ($LASTEXITCODE) { throw "Compose failed for $project" }
}
try {
    New-Item -ItemType Directory -Path $run | Out-Null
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
        $issuer = "http://127.0.0.1:$OidcPort/realms/verity"
        $wrap = [Convert]::ToBase64String([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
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
        }
        $env:VERITY_FIXTURE_OIDC_USERS = ConvertTo-Json -InputObject $actors -Compress
        $realm = @{
            realm='verity'; enabled=$true; sslRequired='none'
            clients=@(@{clientId='verity-console'; protocol='openid-connect'; enabled=$true; publicClient=$true
                standardFlowEnabled=$true; directAccessGrantsEnabled=$false
                redirectUris=@("http://127.0.0.1:$HttpPort/login/oauth2/code/operator")
                attributes=@{'pkce.code.challenge.method'='S256'}})
            users=@(foreach($actor in $actors) {
                @{id=$actor.subject; username=$actor.name; enabled=$true; firstName='Synthetic'; lastName='Operator'
                    email=($actor.name+'@example.test'); emailVerified=$true
                    credentials=@(@{type='password'; value=$actor.password; temporary=$false})}
            })
        }
        $realm | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath "$run/verity-realm.json"
        @"
services:
  idp:
    image: quay.io/keycloak/keycloak:26.8.2@sha256:b12c63c23040beff917078db3d32acfefae21383dc96362cd4b47dd7a9e3ec43
    command: ["start-dev", "--import-realm", "--hostname=http://127.0.0.1:$OidcPort"]
    environment:
      JAVA_OPTS_KC_HEAP: "-Xms128m -Xmx512m"
    ports:
      - "127.0.0.1:${OidcPort}:8080"
    volumes:
      - ./$run/verity-realm.json:/opt/keycloak/data/import/verity-realm.json:ro
  api:
    environment:
      VERITY_SOURCE_KEY_WRAP: "$wrap"
      VERITY_OIDC_ENABLED: "true"
      VERITY_OIDC_ISSUER: "$issuer"
      VERITY_OIDC_AUTHORIZATION_URI: "$issuer/protocol/openid-connect/auth"
      VERITY_OIDC_TOKEN_URI: "$backchannel/token"
      VERITY_OIDC_JWK_URI: "$backchannel/certs"
      VERITY_OIDC_CLIENT_ID: "verity-console"
"@ | Add-Content -LiteralPath "$run/network.yml"
    }
    "Evidence: $run"
    Invoke-ConsoleCompose up -d --build --wait *> "$run/compose.log"
    $url = "http://127.0.0.1:$HttpPort"
    $ready = $false
    for ($i=0; $i -lt 45; $i++) {
        try { $ready = (Invoke-RestMethod "$url/actuator/health" -TimeoutSec 2).status -eq 'UP' } catch {}
        if ($ready) { break }
        Start-Sleep -Seconds 1
    }
    if (!$ready) { throw 'Console API is unavailable' }
    if ($OidcPort) {
        $providerReady = $false
        for ($i=0; $i -lt 45; $i++) {
            try {
                $providerReady = (Invoke-RestMethod "$issuer/.well-known/openid-configuration" -TimeoutSec 2).issuer -eq $issuer
            } catch {}
            if ($providerReady) { break }
            Start-Sleep 1
        }
        if (!$providerReady) { throw 'Local OIDC provider is unavailable' }
        $actors | Where-Object { $_.role -and $_.name -ne 'ungranted' } | ForEach-Object {
            "INSERT INTO operator_grants(issuer,subject,tenant_id,role,granted_by) VALUES ('$issuer','$($_.subject)','$($_.tenant)','$($_.role)','fixture-bootstrap');"
        } | wsl -d $Distro -- docker exec -i "$project-db-1" psql -XAtq -v ON_ERROR_STOP=1 -U verity_bootstrap -d verity
        if ($LASTEXITCODE) { throw 'OIDC grant fixture failed' }
        node verify/operator-oidc-browser.cjs $url $run
    } else {
        node verify/console-browser.cjs $url $run
    }
    if ($LASTEXITCODE) { throw 'Browser workflow failed' }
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
    }
} finally {
    if (Test-Path "$run/network.yml") {
        try { Invoke-ConsoleCompose stop *> "$run/stop.log" } catch { Write-Warning $_ }
    }
    foreach ($name in $options + 'WSLENV') { [Environment]::SetEnvironmentVariable($name,$previous[$name],'Process') }
    Pop-Location
}
