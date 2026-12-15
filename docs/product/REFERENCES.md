# Local browser tooling and references

From Fedora in the worktree use Node 22, installed sandboxed Chromium and the site owner account for the synthetic qualification site. The development-only dependency lock contains Playwright Core 1.65.2 (Apache-2.0), axe-core 4.11.0 (MPL-2.0) and Lighthouse 13.8.0 (Apache-2.0). Never bundle these tools in the application. The driver creates a private browser home, imports only the site's public CA with NSS and uses real sign-in. Use system certutil or point CERTUTIL at a verified, compatible binary. On Fedora 42 the [supplier RPM](https://archives.fedoraproject.org/pub/archive/fedora/linux/updates/42/Everything/x86_64/Packages/n/nss-tools-3.123.1-1.fc42.x86_64.rpm) (MPL-2.0) verified with rpmkeys, SHA-256 `4d6bd848efcc716bb869189e8517e31b1979800cb00806fd7188a11bf1ae72b7`.

```bash
npm ci --prefix verify/product --ignore-scripts --no-audit --no-fund
# Before-capture only, on a separate site running the original application
node verify/product/baseline.cjs verity-maple .local/product/baseline
```

The local run used the same pinned packages under .local/product/tools, NODE_PATH pointing at its node_modules folder and CERTUTIL at its usr/bin/certutil. No certificate warning was ignored. See [Chromium NSS guidance](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/cert_management.md).
