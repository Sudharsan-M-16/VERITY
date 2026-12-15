# Local browser tooling and references

From Fedora in the worktree use Node 22, installed sandboxed Chromium and the site owner account for the synthetic qualification site. The development-only dependency lock contains Playwright Core 1.65.2 (Apache-2.0), axe-core 4.11.0 (MPL-2.0) and Lighthouse 13.8.0 (Apache-2.0). Never bundle these tools in the application. The driver creates a private browser home, imports only the site's public CA with NSS and uses real sign-in. Use system certutil or point CERTUTIL at a verified, compatible binary. On Fedora 42 the [supplier RPM](https://archives.fedoraproject.org/pub/archive/fedora/linux/updates/42/Everything/x86_64/Packages/n/nss-tools-3.123.1-1.fc42.x86_64.rpm) (MPL-2.0) verified with rpmkeys, SHA-256 `4d6bd848efcc716bb869189e8517e31b1979800cb00806fd7188a11bf1ae72b7`.

```bash
npm ci --prefix verify/product --ignore-scripts --no-audit --no-fund
# Before-capture only, on a separate site running the original application
node verify/product/baseline.cjs verity-maple .local/product/baseline
```

The local run used the same pinned packages under .local/product/tools, NODE_PATH pointing at its node_modules folder and CERTUTIL at its usr/bin/certutil. No certificate warning was ignored. See [Chromium NSS guidance](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/cert_management.md).

## Runtime assets

The only new runtime asset from a third party is Inter variable v4.1, downloaded from the [official release](https://github.com/rsms/inter/releases/download/v4.1/Inter-4.1.zip). Archive SHA-256 `9883fdd4a49d4fb66bd8177ba6625ef9a64aa45899767dde3d36aa425756b11e`. The unmodified WOFF2 SHA-256 is `693b77d4f32ee9b8bfc995589b5fad5e99adf2832738661f5402f9978429a8e3`. Inter uses the [SIL Open Font License 1.1](../../src/main/resources/static/console/Inter-OFL.txt). Symbols, mark and illustrations use original SVG geometry. The application does not load the reference sites, test packages or any third-party origin for rendering.
