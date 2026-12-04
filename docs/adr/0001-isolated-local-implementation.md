
# ADR 0001 · Isolated local implementation

Accepted 2026-12-03.

The original Recon checkout stores an earlier SQLite design and has untracked user fixtures. VERITY inherits its committed Git history in a separate working tree. The code uses a Java 21 and Spring Boot 4.1.3 modular monolith with PostgreSQL 18.7, Spring JDBC, and Flyway. API, workers, and migrations use separate process profiles. The prior design package stays as historical context.

Editing Recon directly would mingle implementation with existing user fixtures. Creating an independent repository would discard the history. The local clone preserves both. PostgreSQL exposes actual constraint and locking behavior to the tests. The local cost is a database dependency supplied by Fedora WSL Docker Compose.

The bootstrap role provisions a non-superuser migration owner and restricted runtime login. The runtime chooses UTC because PostgreSQL rejected the Windows JVM timezone alias `Asia/Calcutta`. The WSL test runner uses an isolated Docker config since the shared config invokes an unavailable Windows credential helper.

Upstream versions are documented at [Spring Boot 4.1.3](https://spring.io/blog/2026/11/20/spring-boot-4-1-3-available-now/), [Maven release history](https://maven.apache.org/docs/history.html), and [PostgreSQL 18.7](https://www.postgresql.org/docs/release/18.7/).

The Maven wrapper pins both platform archive variants. Windows and ZIP-capable Linux use the ZIP checksum. The Temurin container lacks unzip and uses the independently verified tar.gz checksum.
