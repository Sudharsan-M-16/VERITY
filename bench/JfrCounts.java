import java.nio.file.Path;
import jdk.jfr.consumer.RecordingFile;

/** Count selected stack-bearing events without expanding the recording into JSON. */
class JfrCounts {
    public static void main(String[] args) throws Exception {
        long execution = 0, bcrypt = 0, pool = 0, jdbcRead = 0, tenantLock = 0;
        try (var recording = new RecordingFile(Path.of(args[0]))) {
            while (recording.hasMoreEvents()) {
                var event = recording.readEvent();
                var stack = event.getStackTrace();
                if (stack == null) {
                    continue;
                }
                var frames = stack.getFrames();
                switch (event.getEventType().getName()) {
                    case "jdk.ExecutionSample" -> {
                        execution++;
                        if (frames.stream().anyMatch(frame -> frame.getMethod().getType().getName()
                                .equals("org.springframework.security.crypto.bcrypt.BCrypt"))) {
                            bcrypt++;
                        }
                    }
                    case "jdk.ThreadPark" -> {
                        if (frames.stream().anyMatch(frame -> frame.getMethod().getType().getName()
                                .equals("com.zaxxer.hikari.util.ConcurrentBag"))) {
                            pool++;
                        }
                    }
                    case "jdk.SocketRead" -> {
                        if (frames.stream().anyMatch(frame -> frame.getMethod().getType().getName()
                                .equals("org.postgresql.core.v3.QueryExecutorImpl"))) {
                            jdbcRead++;
                        }
                        if (frames.stream().anyMatch(frame -> frame.getMethod().getType().getName()
                                .equals("com.verity.ledger.LedgerWorker") && frame.getMethod().getName().equals("lockTenant"))) {
                            tenantLock++;
                        }
                    }
                    default -> { }
                }
            }
        }
        System.out.printf("""
                {"execution_samples":%d,"bcrypt_execution_samples":%d,"thresholded_hikari_park_events":%d,
                 "thresholded_jdbc_socket_reads":%d,"thresholded_tenant_lock_socket_reads":%d}
                """, execution, bcrypt, pool, jdbcRead, tenantLock);
    }
}
