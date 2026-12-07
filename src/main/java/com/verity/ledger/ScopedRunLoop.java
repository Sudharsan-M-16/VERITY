package com.verity.ledger;

import com.verity.api.ScopedRuns;
import org.springframework.context.annotation.Profile;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
@Profile("worker")
class ScopedRunLoop {
    private final ScopedRuns runs;

    ScopedRunLoop(ScopedRuns runs) {
        this.runs = runs;
    }

    @Scheduled(fixedDelayString = "${VERITY_RUN_POLL_MS:1000}")
    void poll() {
        runs.processOne();
    }
}
