package dev.countersign.control.merge;

import dev.countersign.control.Settings;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

/** The bare git repository that holds the pipeline's code. Only this service moves its main branch. */
@Component
public class PipelineRepo {
  private static final String MAIN = "refs/heads/main";
  private final Settings settings;

  public PipelineRepo(Settings settings) {
    this.settings = settings;
  }

  public String head() {
    return git("rev-parse", MAIN);
  }

  /** Moves main from `expected` to `commit`. Git does this atomically, or not at all. */
  public void move(String expected, String commit) {
    if (head().equals(commit)) {
      return; // already done by an earlier try
    }
    git("update-ref", MAIN, commit, expected);
  }

  private String git(String... args) {
    var command = new ArrayList<>(List.of("git", "--git-dir", settings.pipelineRepo().toString()));
    command.addAll(List.of(args));
    try {
      Process p = new ProcessBuilder(command).redirectErrorStream(true).start();
      String out = new String(p.getInputStream().readAllBytes()).strip();
      if (!p.waitFor(10, TimeUnit.SECONDS) || p.exitValue() != 0) {
        throw new IllegalStateException("git " + args[0] + ": " + out);
      }
      return out;
    } catch (IOException e) {
      throw new IllegalStateException(e);
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      throw new IllegalStateException(e);
    }
  }
}
