# Browser write protection

The V21 API checks browser request metadata before running credential and role checks on unsafe methods. A supplied `Sec-Fetch-Site` must be `same-origin`. A supplied `Origin` must match the servlet request's scheme, host, and effective port. The API rejects a malformed, opaque, duplicate, or mismatched value with HTTP 403. Requests without either header continue through the usual API authentication and authorization filters. [Fetch Metadata](https://www.w3.org/TR/fetch-metadata/#sec-fetch-site-header) · [Fetch Standard](https://fetch.spec.whatwg.org/)

The console and command-line clients share write endpoints. The origin check retains that contract while constraining browser traffic. A separate session-only write API would support mandatory session tokens and would require migrating the console as well as maintaining both access paths. Define the session CSRF controls when adding OIDC login. Verify forwarded scheme and authority at the future trusted staging proxy before deploying there.

Cover the request boundary with authenticated negative fixtures and with same-origin Edge submissions. Confirm in PostgreSQL that denied requests create no receipt. The identity provider, session lifecycle, privileged MFA, live user administration, source provisioning, and key rotation remain V21 work.
