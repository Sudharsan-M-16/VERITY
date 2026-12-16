package com.verity.ledger;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@Profile("worker")
class WorkerLoop {
    private static final int WORK_PER_POLL = 32;
    private final LedgerWorker worker;
    private final int batchSize;

    WorkerLoop(LedgerWorker worker, @Value("${VERITY_WORKER_BATCH_SIZE:1}") int batchSize) {
        if (batchSize < 1 || batchSize > WORK_PER_POLL) {
            throw new IllegalArgumentException("VERITY_WORKER_BATCH_SIZE must be between 1 and 32");
        }
        this.worker = worker;
        this.batchSize = batchSize;
    }

    @Scheduled(fixedDelay = 1_000)
    void refreshAfterMigrationOrFailure() {
        worker.refreshOne();
    }

    @Scheduled(fixedDelayString = "${VERITY_WORKER_POLL_MS:100}")
    void drain() {
        int processed = 0;
        while (processed < WORK_PER_POLL) {
            int done = worker.processBatch(Math.min(batchSize, WORK_PER_POLL - processed));
            if (done == 0) {
                return;
            }
            processed += done;
        }
    }
}
