package com.verity;

import static org.assertj.core.api.Assertions.assertThat;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

/** A seed selects a whole two-tenant pair for local diagnosis. Qualification uses every pair. */
@EnabledIfEnvironmentVariable(named = "VERITY_IT_ADMIN_JDBC_URL", matches = ".+")
class GrammarPostgresIT extends PostgresFixture {
    @Test
    void compareGeneratedPairsAgainstSourceOnlyReconstruction() throws Exception {
        var folder = Files.createTempDirectory(Path.of("target"), "grammar-");
        System.out.println("Grammar trace " + folder);
        var inputs = folder.resolve("inputs.json");
        python("verify.lifecycle_grammar", "--write", inputs.toString());
        var trials = JSON.readTree(Files.readString(inputs));
        assertThat(trials.size()).isEqualTo(System.getProperty("verity.seed") == null ? 128 : 2);
        try (var out = Files.newBufferedWriter(folder.resolve("observations.ndjson"))) {
            for (int i = 0; i < trials.size(); i += 2) {
                try {
                    var pair = JSON.createArrayNode().add(trials.get(i)).add(trials.get(i + 1));
                    out.write(GeneratedLifecyclePostgresIT.observePairs(pair, true).toString());
                    out.newLine();
                    out.flush();
                } catch (Exception | AssertionError failure) {
                    throw new AssertionError("Export stopped at pair beginning with "
                            + trials.get(i).path("seed") + " in " + folder, failure);
                }
            }
        }
        python("verify.compare_grammar", folder.toString());
    }

    private static void python(String module, String... args) throws Exception {
        var executable = System.getProperty("os.name").startsWith("Windows") ? "python" : "python3";
        var command = new ArrayList<>(List.of(executable, "-B", "-m", module));
        command.addAll(List.of(args));
        if (System.getProperty("verity.seed") != null) {
            command.add("--seed");
            command.add(System.getProperty("verity.seed"));
        }
        var process = new ProcessBuilder(command).redirectErrorStream(true).start();
        var output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        System.out.print(output);
        assertThat(process.waitFor()).as("%s %s", module, output).isZero();
    }
}
