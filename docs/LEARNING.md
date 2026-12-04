
# Learning checkpoint

- Trace canonical receipt bytes through durable acceptance. Explain why a fresh transport ID for an existing capture does not produce another journal.
- Calculate the shortfall from 10,000,000 paise gross, 250,000 fees, 500,000 refunds, 200,000 chargebacks, and 8,900,000 observed bank cash. Compare the signed delta and receivable balance with the integration fixture.
- Trace the process-kill test. Identify which transaction holds the source receipt and which transaction holds the provisional journal. Explain why another process can recover the queue item.

- Compare the queue claim plans from the SQL probe. Identify where the baseline filters completed history and why PostgreSQL can choose the partial index when the SQL explicitly states its predicate. Explain why a lookup result is independent of end-to-end throughput.
- Explain how the payment case timeline differs from its latest snapshot. Trace an order from pending to a missing case after a processor closure, then to resolved after matching late evidence.
