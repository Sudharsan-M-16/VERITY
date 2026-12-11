# Local operator sign-in

VERITY uses the Spring Security authorization code flow. Keycloak authenticates the operator and returns a signed ID token. PostgreSQL maps its issuer and subject to one VERITY tenant and one role. VERITY uses a generated operator ID in its financial audit history. Provider usernames, email addresses, and role claims cannot grant VERITY access. [Spring Security OAuth2 login](https://docs.spring.io/spring-security/reference/servlet/oauth2/)

OIDC mode disables demo Basic credentials for human operators. Producer and monitor credentials keep their existing API behavior. Console sessions use HttpOnly and SameSite=Lax cookies, a 15-minute idle timeout, and a CSRF token on writes. Local sign-out invalidates the VERITY session. The Keycloak session can remain active. For local HTTP the cookie is available on loopback. HTTPS deployments must set `VERITY_SESSION_COOKIE_SECURE=true`.

The fixture enables OIDC through a disposable Compose override. The OIDC issuer and authorization URI are browser-visible. Token and signing-key requests use the private Compose network. The fixture uses Keycloak development mode and generated synthetic credentials. Its realm requires S256 PKCE and restricts the redirect URI to the disposable VERITY port. [Keycloak container documentation](https://www.keycloak.org/server/containers)

```powershell
npm install --prefix .local/v20-browser --no-audit --no-fund playwright-core@1.65.2
.\scripts\verify-console.ps1 -NetworkSubnet 10.93.77.0/24 -HttpPort 58186 -OidcPort 58187
```

The verifier seeds the first administrator through the disposable database bootstrap role. In the console's **Administration** tab, grant a known Keycloak subject one role. The issuer and tenant come from the administrator's authenticated context. Revocation is permanent and invalidates the operator's VERITY session on its next protected request. Provision identity-provider accounts and bootstrap administrators at the identity boundary. The console manages access grants.

In **Sources**, provision a new key ID for a specific source with a 32-byte random secret encoded as Base64. Transfer the secret through an approved secret channel. VERITY stores it under a separate 32-byte AES-GCM wrapping key in `VERITY_SOURCE_KEY_WRAP`. The API returns key metadata. All API processes using the store need the same wrapping key. Preserve it separately from database backups.

To rotate a managed source key, give its replacement a fresh ID and secret. Both keys work during the overlap. Move the producer to the replacement, verify a receipt, and revoke the old key. Source scope and tenant remain bound to the pair. Configured startup keys can still be revoked through the existing action. Managed key rotation applies to keys provisioned in the database.

Privileged MFA, wrapping-key rotation, federated logout, and production HTTPS remain outside the local gate.
