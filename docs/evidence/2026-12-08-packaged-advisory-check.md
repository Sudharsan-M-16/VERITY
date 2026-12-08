# Packaged Maven advisory check

The audit examined the Java 21 application artifact from the V16 packaged gate. SHA-256 `39d5d578d85fb7940ce8d56654d5ebeeB812172f83f073dc17cb000bc4fd5448`. It matched 65 packaged libraries byte-for-byte to coordinates in the Maven cache. The Boot jar-mode tools library matched the published Maven Central SHA-256. This mapped all 66 packaged libraries.

```powershell
python scripts/audit-packaged-maven.py target/verity-0.1.0-SNAPSHOT.jar --output .local/omega-osv-full.json
```

The December 8 OSV batch returned zero advisories across the 66 exact Maven versions and no partial pages. The outbound query contained only public Maven coordinates and versions. Raw response `.local/omega-osv-full.json`.

This point-in-time check excludes container OS packages, the Java runtime, Maven plugins, test dependencies and unknown vulnerabilities. [OSV batch API](https://google.github.io/osv.dev/post-v1-querybatch/)
