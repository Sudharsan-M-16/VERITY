# Binary redistribution review

**The binary and image hold remains open.** The [source prerelease](README.md) and [owner decision](../v21/LICENSING-DECISION.md) cover original material and the synthetic walkthrough. No application JAR or container ships with them. Use this review to scope a future distribution. It records provenance and missing evidence, without deciding legal compatibility.

## What was compared

The unsigned Windows build of `553e131` has SHA-256 `7daa0fdcc5d201b965e33e3fc2cde5e0cd6006793935e35fe07965922831747a`. Its 79 nested libraries reproduce [the declaration inventory](libraries.json) byte for byte with the recorded Maven cache. The revision field there identifies the [earlier input BOM](../v21/d08752a-bom.json). Its 140 operating system rows belong to the earlier image.

- The 79 nested JAR hashes matched the corresponding [Maven Central](https://repo.maven.apache.org/maven2/) artifacts. The comparison used 69 published SHA-256 files and 10 digests computed over the downloaded JAR bytes. All 87 distinct POMs in the inventory's 78 lookup chains matched Central. The remaining declaration, Spring Boot jarmode tools, came from its embedded notice.
- The original name filter found 107 license and notice entries in 59 libraries. **20 libraries lack such entries.** Check their POMs and upstream release materials. Jackson and Log4j have five further files to inspect below.
- [Source archive checksums](sources.sha256) cover one source archive for each nested library, the Boot loader and 11 additional source candidates identified below. Paths are relative to Maven Central. A matching version or checksum alone cannot prove which sources, changes or build inputs produced relocated code. No publisher signatures or source offers are implied.

## Inspect beyond the nested JAR list

| Component | Observed content and review action |
| --- | --- |
| Spring Boot 4.1.3 | The 99 loader classes at the archive root and the filesystem provider registration matched both the [standalone loader](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-loader/4.1.3/) and the copy in [loader tools](https://repo.maven.apache.org/maven2/org/springframework/boot/spring-boot-loader-tools/4.1.3/). The two loader archives differ only in manifest content. Their license and notice match the copies in the nested Boot library. Include applicable attributions in the delivered package. |
| Spring Framework 7.0.11 | `spring-core` contains relocated ASM, CGLIB, JavaPoet and Objenesis classes. Its license names ASM 9.9.1, CGLIB 3.3, JavaPoet 0.10.0 and Objenesis 3.5. Verify the CGLIB 3.3.0 source candidate. The separate ASM 9.11.1 JAR has its own terms. Also check the AOP Alliance namespace in `spring-aop`. |
| Jackson Core 3.1.8 | Inspect `FastDoubleParser-LICENSE`, `FastDoubleParser-ThirdParty-LICENSE` and `Schubfach-LICENSE` under `META-INF`. The [tagged build](https://github.com/FasterXML/jackson-core/blob/jackson-core-3.1.8/pom.xml) names FastDoubleParser 2.0.1. Review the MIT and Boost texts and their attributions. |
| Nimbus JOSE + JWT 10.9.1 | Relocated classes and embedded Maven metadata identify Gson 2.13.1 and JCIP annotations 1.0-1. JCIP is also a separate nested JAR. Reconcile both copies. |
| Prometheus exposition formats 1.7.0 | The relocated namespace names Protobuf 4.35.0. Confirm the matching artifact and preserve its separate terms. This library is distinct from the monitoring service. |
| PostgreSQL JDBC 42.7.14 | Match the four embedded license paths for SCRAM client and common 3.2, SASLprep and Stringprep 2.2 to the relocated code. |
| Log4j and Tomcat | Inspect `META-INF/DEPENDENCIES` in both Log4j 2.25.5 JARs. Read the additional component terms inside Tomcat's combined license. A top-level declaration can miss these. |

## Reproduce and close the hold

From the [prepared build](../EXTERNAL-REPRODUCTION.md#application-smoke-test), use the Maven repository from that build. For the default user cache omit `--repo`. Keep generated files private.

```sh
python -B verify/jar_licenses.py --bom docs/v21/d08752a-bom.json --application target/verity-0.1.0-SNAPSHOT.jar --repo .local/maven/repository --output .local/library-review.json
```

The script verifies nested hashes against the input BOM. Its metadata depends on the local cache. Compare the result with `libraries.json`, investigate any difference and inspect additional archive members separately. To verify previously obtained source material, preserve the relative paths under a separate directory and run `sha256sum -c` with the absolute path to `sources.sha256` from that directory.

1. **Release owner and license reviewer.** Freeze the actual artifacts. Map each component, bundled copy, text, modification and selected license to its hash. Review [Apache section 4](https://www.apache.org/licenses/LICENSE-2.0), MIT and BSD notices, [Inter OFL](../../src/main/resources/static/console/Inter-OFL.txt), [Logback's alternatives](https://logback.qos.ch/license.html), Jakarta Annotations' EPL and conditional secondary terms, and HdrHistogram's CC0 and BSD options. Provide applicable license texts, attribution, change notices and any required corresponding source or offers. Verify recipients can access them.
2. **Supplier and security reviewers.** Inventory each proposed runtime, base OS, database, identity and monitoring image separately. Resolve or formally disposition [G2.a–c](../RESIDUAL-WORK.md#v21-release-holds) and repeat affected checks. This review cannot clear a future image.
3. **Custodian and separate release approver.** Verify the exact signed candidate, identity, revocation and rejection behavior, then record smoke, compatibility and recovery results against that digest. Obtain explicit distribution approval. Production authorization remains a separate decision.
