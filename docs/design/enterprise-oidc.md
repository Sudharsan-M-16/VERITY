# Local operator sign-in

VERITY uses the Spring Security authorization code flow. Keycloak authenticates the operator and returns a signed ID token. PostgreSQL maps its issuer and subject to one VERITY tenant and one role. VERITY uses a generated operator ID in its financial audit history. Provider usernames, email addresses, and role claims cannot grant VERITY access. [Spring Security OAuth2 login](https://docs.spring.io/spring-security/reference/servlet/oauth2/)

OIDC mode disables demo Basic credentials for human operators. Producer and monitor credentials keep their existing API behavior. Console sessions use PostgreSQL-backed Spring Session, HttpOnly and SameSite=Lax cookies, and a CSRF token on writes. A session expires after 15 minutes idle or when its ID token expires. On sign-out, VERITY invalidates its shared session. If `VERITY_OIDC_LOGOUT_URI` is configured, the browser also navigates to the provider's logout endpoint. [Spring Session JDBC](https://docs.spring.io/spring-session/reference/configuration/jdbc.html) · [Spring OIDC logout](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/logout.html)

Set `VERITY_OIDC_PRIVILEGED_ACR` to the assurance value your provider issues after MFA. VERITY checks the signed ID token before allocating an administrator or reviewer session. HTTPS deployments must set `VERITY_SESSION_COOKIE_SECURE=true`. [Keycloak assurance levels](https://www.keycloak.org/docs/latest/server_admin/)

The fixture enables OIDC through a disposable Compose override. The OIDC issuer and authorization URI are browser-visible. Token and signing-key requests use the private Compose network. The fixture uses Keycloak development mode and generated synthetic credentials. Its realm requires S256 PKCE and restricts the redirect URI to the disposable VERITY port. [Keycloak container documentation](https://www.keycloak.org/server/containers)

```powershell
npm install --prefix .local/v20-browser --no-audit --no-fund playwright-core@1.65.2
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.77.0/24 -HttpPort 58186 -OidcPort 58187
```

The verifier seeds the first administrator through the disposable database bootstrap role. In the console's **Administration** tab, grant a known Keycloak subject one role. The issuer and tenant come from the administrator's authenticated context. Revocation is permanent and invalidates the operator's VERITY session on its next protected request. Provision identity-provider accounts and bootstrap administrators at the identity boundary. The console manages access grants.

In **Sources**, provision a new key ID for a specific source with a 32-byte random secret encoded as Base64. Transfer the secret through an approved secret channel. VERITY stores it under a separate 32-byte AES-GCM wrapping key in `VERITY_SOURCE_KEY_WRAP`. The API returns key metadata. All API processes using the store need the same wrapping key. Preserve it separately from database backups.

To rotate a managed source key, give its replacement a fresh ID and secret. Both keys work during the overlap. Move the producer to the replacement, verify a receipt, and revoke the old key. Source scope and tenant remain bound to the pair. Configured startup keys can still be revoked through the existing action. Managed key rotation applies to keys provisioned in the database.

## Verify the secure local topology

```powershell
$env:JAVA_HOME = (Get-ChildItem .local/jdk21 -Directory | Select-Object -First 1).FullName
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.84.0/24 -HttpPort 58190 -OidcPort 58191 -PeerPort 58192
```

This fixture publishes HTTPS on loopback for Keycloak and two API processes. Node verifies the generated certificate and hostname before the browser starts. The Keycloak flow maps level 1 to password and level 2 to password plus TOTP. A production deployment needs an approved trust chain and its own identity provider configuration. The fixture uses private-network HTTP for token and signing-key requests.

## Rotate a wrapping key

1. Configure both wrapping generations on every API instance before creating ciphertext with the new generation. Keep one active and one previous generation per process.
2. Switch writes to the new key. Set `VERITY_SOURCE_KEY_WRAP_ID` and `VERITY_SOURCE_KEY_WRAP` to the new pair. Keep the old pair in `VERITY_SOURCE_KEY_WRAP_PREVIOUS_ID` and `VERITY_SOURCE_KEY_WRAP_PREVIOUS`.
3. As an MFA-authenticated administrator, POST `/api/v1/admin/source-keys/rewrap?targetVersion=<new-id>&limit=25` with the session CSRF token. Each batch updates the tenant's ciphertext and records the change in PostgreSQL. An instance with a different active version returns 409.
4. Verify PostgreSQL has no rows using the old version, then verify signed producer traffic. Retire the previous key from live configuration only after checking all tenants and preserving access for backups that still depend on it.
