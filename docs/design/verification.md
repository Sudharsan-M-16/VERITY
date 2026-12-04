
# Verification protocol

The Maven suite creates a new physical database and applies Flyway using the migration owner before opening a real HTTP API under the restricted runtime login. A separate JVM runs the packaged worker. The worker crash barrier lives in a temporary integration-test trigger. It holds the first worker during a journal insert so the test can check transaction invisibility and observe a second worker waiting on the same tenant lock. The restart demo restarts only the uniquely named PostgreSQL Compose service and compares receipt IDs and journal-derived results before and after startup.

The Python oracle uses only canonical input and implements a narrow clear-settlement and shortfall model independently of the production Java service. The runner verifies input and generator-label hashes, compares both expected projections, and checks the exact journal entries, payout allocations, terminal statuses, and debit-positive account balances. SQL checks inspect journals, receipt/work links, duplicates, queue drain, and payout allocation reuse.

The seeded generator streams NDJSON. The smoke runner retains its inputs and projections in memory and uses a configurable number of closed-loop clients. Receipt latency includes client round trip and HTTP authentication. Terminal elapsed time includes polling and is reported separately from intake elapsed time. The smoke run has no warm-up, repeated trials, fixed offered rate, or performance baseline.
