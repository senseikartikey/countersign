package dev.countersign.control.merge;

import dev.countersign.control.Settings;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpRequest.BodyPublishers;
import java.net.http.HttpResponse.BodyHandlers;
import java.time.Duration;
import java.util.Map;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** The Nessie catalog. Only this service moves its main branch. */
@Component
public class DataCatalog {
  private final HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
  private final JsonMapper json;
  private final String api;

  public DataCatalog(Settings settings, JsonMapper json) {
    this.api = settings.nessie() + "/api/v2/trees/";
    this.json = json;
  }

  public String head() {
    return call("GET", "main", null).at("/reference/hash").asString();
  }

  /**
   * Merges `commit` of `branch` into main as one commit that carries `label`.
   *
   * <p>Nessie allows a merge when main moved on another table (ADR 0002), so main must be at `base`. The caller holds the
   * pipeline lock. If an earlier try merged and then crashed, the label is found on main and nothing is merged again.
   */
  public void merge(String branch, String commit, String base, String label) {
    if (isMerged(base, label)) {
      return;
    }
    String now = head();
    if (!now.equals(base)) {
      throw new IllegalStateException("data main is at " + now + ", not at the verified " + base);
    }
    call("POST", "main@" + base + "/history/merge",
        Map.of("fromRefName", branch, "fromHash", commit, "commitMeta", Map.of("message", label)));
  }

  /** True when main is exactly the verified base plus our merge. */
  public boolean isMerged(String base, String label) {
    JsonNode log = call("GET", "main/history?max-records=2", null).get("logEntries");
    return log.size() == 2 && log.get(1).at("/commitMeta/hash").asString().equals(base)
        && log.get(0).at("/commitMeta/message").asString().equals(label);
  }

  /** Points main back at `base`, but only if our merge is the only thing on top of it. */
  public void undo(String base, String label) {
    String now = head();
    if (now.equals(base)) {
      return;
    }
    if (!isMerged(base, label)) {
      throw new IllegalStateException("data main has changes that are not ours; a person must look");
    }
    call("PUT", "main@" + now + "?type=BRANCH", Map.of("type", "BRANCH", "name", "main", "hash", base));
  }

  private JsonNode call(String method, String path, Object body) {
    var request = HttpRequest.newBuilder(URI.create(api + path)).timeout(Duration.ofSeconds(30))
        .header("Content-Type", "application/json")
        .method(method, body == null ? BodyPublishers.noBody() : BodyPublishers.ofString(json.writeValueAsString(body)))
        .build();
    try {
      var response = http.send(request, BodyHandlers.ofString());
      if (response.statusCode() >= 300) {
        throw new IllegalStateException(method + " " + path + ": " + response.statusCode() + " " + response.body());
      }
      return json.readTree(response.body().isEmpty() ? "{}" : response.body());
    } catch (java.io.IOException e) {
      throw new IllegalStateException(e);
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      throw new IllegalStateException(e);
    }
  }
}
