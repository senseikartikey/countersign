package dev.countersign.control;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import dev.countersign.control.store.IncidentStore;
import dev.countersign.control.workflow.Messages.Verification;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import tools.jackson.databind.json.JsonMapper;

/** The rules the database enforces by itself, tested as the role the app uses. Needs `make up`. */
class IncidentStoreTest {
  private static final String URL = "jdbc:postgresql://127.0.0.1:5433/control";
  private static final JdbcClient DB = JdbcClient.create(new DriverManagerDataSource(URL, "control_app", "control-app-dev"));
  private final IncidentStore store = new IncidentStore(DB, JsonMapper.builder().build());
  private String id;

  @BeforeAll
  static void migrate() {
    try (var c = DriverManager.getConnection(URL, "control", "control-dev")) {
      Flyway.configure().dataSource(URL, "control", "control-dev").load().migrate();
    } catch (SQLException e) {
      assumeTrue(false, "Postgres is not running");
    }
  }

  /** Only the owner may delete, and only tests ever do. */
  @AfterAll
  static void leaveNothingInTheQueue() {
    var owner = JdbcClient.create(new DriverManagerDataSource(URL, "control", "control-dev"));
    for (String table : new String[] {"audit_event", "decision", "verdict", "proposal", "incident"}) {
      String key = table.equals("incident") ? "id LIKE 'inc-test-%'"
          : table.equals("decision") ? "binding IN (SELECT binding FROM verdict WHERE incident_id LIKE 'inc-test-%')" : "incident_id LIKE 'inc-test-%'";
      owner.sql("DELETE FROM " + table + " WHERE " + key).update();
    }
  }

  @BeforeEach
  void open() {
    id = "inc-test-" + UUID.randomUUID();
    assertThat(store.open(id, Map.of("id", id))).isTrue();
  }

  private String verdict(int attempt, String result) {
    store.saveProposal(id, attempt, "agent:test", Map.of("outcome", "patch"));
    return store.saveVerdict(id, attempt, 1, new Verification(Map.of("result", result, "checks", List.of()), null, Map.of("metric", "arrivals")));
  }

  @Test
  void repeatingAnyWriteChangesNothing() {
    assertThat(store.open(id, Map.of("id", id))).isFalse();
    store.moveTo(id, 1, "INVESTIGATING", "");
    store.moveTo(id, 2, "PROPOSED", "patch");
    store.moveTo(id, 1, "INVESTIGATING", ""); // late repeat of an older step
    assertThat(store.find(id).orElseThrow().state()).isEqualTo("PROPOSED");
    assertThat(verdict(1, "PASS")).isEqualTo(verdict(1, "PASS"));
    assertThat(store.timeline(id)).hasSize(3);
  }

  /** The pipeline run (Python) inserts the lock row and never commits it. Until it is done, no incident can merge. */
  @Test
  void aPipelineRunKeepsIncidentsFromMerging() throws SQLException {
    try (var run = DriverManager.getConnection(URL, "pipeline_run", "pipeline-run-dev"); var s = run.createStatement()) {
      run.setAutoCommit(false);
      s.executeUpdate("INSERT INTO pipeline_lock (pipeline, holder) VALUES ('ed_analytics', 'run-test')");
      var source = new DriverManagerDataSource(URL + "?options=-c%20lock_timeout=300ms", "control_app", "control-app-dev");
      var impatient = new IncidentStore(JdbcClient.create(source), JsonMapper.builder().build());
      assertThatThrownBy(() -> impatient.takeLock(id)).hasMessageContaining("lock timeout");
      run.rollback(); // or the run dies; Postgres does the same
      assertThat(impatient.takeLock(id)).isTrue();
      impatient.releaseLock(id);
    }
  }

  @Test
  void theNumbersBeforeAndAfterAreKeptForThePersonWhoDecides() {
    verdict(1, "PASS");
    assertThat(store.packet(id).get("verdicts").toString()).contains("changes").contains("arrivals");
  }

  @Test
  void theProposerCannotApprove() {
    String binding = verdict(1, "PASS");
    assertThatThrownBy(() -> store.decide(id, binding, "agent:test", true, "")).hasMessageContaining("the proposer cannot approve");
    assertThat(store.findDecision(binding)).isEmpty();
  }

  @Test
  void nobodyCanApproveWhatTheVerifierRefused() {
    String binding = verdict(1, "REJECT");
    assertThatThrownBy(() -> store.decide(id, binding, "approver", true, "")).hasMessageContaining("cannot be approved");
  }

  @Test
  void aDecisionIsFinalButCanBeRepeated() {
    String binding = verdict(1, "PASS");
    assertThat(store.decide(id, binding, "approver", true, "")).isTrue();
    assertThat(store.decide(id, binding, "approver", true, "")).isTrue();
    assertThat(store.decide(id, binding, "approver", false, "")).isFalse();
    assertThat(store.findDecision(binding).orElseThrow().approved()).isTrue();
  }

  @Test
  void theAppCannotRewriteHistory() {
    verdict(1, "REJECT");
    for (String sql : List.of("DELETE FROM audit_event", "UPDATE audit_event SET actor = 'x'", "UPDATE verdict SET result = 'PASS'",
        "UPDATE decision SET approved = true", "TRUNCATE audit_event CASCADE", "DROP TRIGGER no_self_approval ON decision")) {
      assertThatThrownBy(() -> DB.sql(sql).update()).as(sql).hasStackTraceContaining("ERROR");
    }
  }
}
