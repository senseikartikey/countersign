package dev.countersign.control.store;

import dev.countersign.control.workflow.Messages.Decision;
import dev.countersign.control.workflow.Messages.Verification;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Postgres. Writes are keyed so that repeating one changes nothing. */
@Repository
public class IncidentStore {
  private static final String PIPELINE = "ed_analytics";

  public record Summary(String id, JsonNode symptom, String state, String detail, String openedAt, String updatedAt) {}

  public record Event(int seq, String actor, String action, String detail, String at) {}

  private final JdbcClient db;
  private final JsonMapper json;

  public IncidentStore(JdbcClient db, JsonMapper json) {
    this.db = db;
    this.json = json;
  }

  /** False if this incident is already known. */
  @Transactional
  public boolean open(String id, Map<String, Object> symptom) {
    boolean fresh = db.sql("INSERT INTO incident (id, symptom, state) VALUES (?, ?::jsonb, 'DETECTED') ON CONFLICT DO NOTHING")
        .params(id, json.writeValueAsString(symptom)).update() == 1;
    if (fresh) {
      audit(id, 0, "detector", "DETECTED", "");
    }
    return fresh;
  }

  @Transactional
  public void moveTo(String id, int seq, String state, String detail) {
    int changed = db.sql("UPDATE incident SET state = ?, state_seq = ?, detail = ?, updated_at = now() WHERE id = ? AND state_seq < ?")
        .params(state, seq, detail, id, seq).update();
    if (changed == 1) {
      audit(id, seq, "control-plane", state, detail);
    }
  }

  public void audit(String id, int seq, String actor, String action, String detail) {
    db.sql("INSERT INTO audit_event (incident_id, seq, actor, action, detail) VALUES (?, ?, ?, ?, ?) ON CONFLICT DO NOTHING")
        .params(id, seq, actor, action, detail).update();
  }

  public void saveProposal(String id, int attempt, String proposer, Map<String, Object> body) {
    db.sql("INSERT INTO proposal (incident_id, attempt, proposer, body) VALUES (?, ?, ?, ?::jsonb) ON CONFLICT DO NOTHING")
        .params(id, attempt, proposer, json.writeValueAsString(body)).update();
  }

  public String saveVerdict(String id, int attempt, int round, Verification v) {
    String build = json.writeValueAsString(v.build());
    var d = v.verdict();
    String binding = sha256(String.join("\n", id, "" + attempt, "" + round, "" + d.get("result"), "" + d.get("base_commit"),
        "" + d.get("patch_sha256"), "" + d.get("data_sha256"), "" + d.get("verifier_version"), build));
    db.sql("INSERT INTO verdict (incident_id, attempt, round, result, body, build, binding, changes) VALUES (?, ?, ?, ?, ?::jsonb, ?::jsonb, ?, ?::jsonb) ON CONFLICT DO NOTHING")
        .params(id, attempt, round, v.result(), json.writeValueAsString(d), build, binding, json.writeValueAsString(v.changes())).update();
    return db.sql("SELECT binding FROM verdict WHERE incident_id = ? AND attempt = ? AND round = ?")
        .params(id, attempt, round).query(String.class).single();
  }

  /** Records an answer. The same answer twice is fine; a different one is false. Throws if the database's rules forbid it. */
  @Transactional
  public boolean decide(String id, String binding, String approver, boolean approved, String note) {
    int added = db.sql("INSERT INTO decision (binding, approver, approved, note) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING")
        .params(binding, approver, approved, note).update();
    if (added == 0) {
      return findDecision(binding).filter(d -> d.approver().equals(approver) && d.approved() == approved).isPresent();
    }
    int seq = db.sql("SELECT state_seq FROM incident WHERE id = ?").param(id).query(Integer.class).single();
    audit(id, seq, approver, approved ? "APPROVED" : "REFUSED", note);
    return true;
  }

  public Optional<Decision> findDecision(String binding) {
    return db.sql("SELECT approver, approved, note FROM decision WHERE binding = ?").param(binding)
        .query((r, n) -> new Decision(binding, r.getString(1), r.getBoolean(2), r.getString(3))).optional();
  }

  public boolean takeLock(String holder) {
    db.sql("INSERT INTO pipeline_lock (pipeline, holder) VALUES (?, ?) ON CONFLICT DO NOTHING").params(PIPELINE, holder).update();
    return db.sql("SELECT holder FROM pipeline_lock WHERE pipeline = ?").param(PIPELINE).query(String.class).optional()
        .filter(holder::equals).isPresent();
  }

  public void releaseLock(String holder) {
    db.sql("DELETE FROM pipeline_lock WHERE pipeline = ? AND holder = ?").params(PIPELINE, holder).update();
  }

  public List<Summary> list() {
    return db.sql("SELECT * FROM incident ORDER BY opened_at DESC LIMIT 200").query((r, n) -> summary(r)).list();
  }

  public Optional<Summary> find(String id) {
    return db.sql("SELECT * FROM incident WHERE id = ?").param(id).query((r, n) -> summary(r)).optional();
  }

  /** Everything a person needs to decide: what was proposed, what was checked, and what happened when. */
  public Map<String, Object> packet(String id) {
    var proposals = db.sql("SELECT attempt, proposer, body FROM proposal WHERE incident_id = ? ORDER BY attempt").param(id)
        .query((r, n) -> Map.of("attempt", r.getInt(1), "proposer", r.getString(2), "body", json.readTree(r.getString(3)))).list();
    var verdicts = db.sql("SELECT attempt, round, body, binding, changes FROM verdict WHERE incident_id = ? ORDER BY attempt, round").param(id)
        .query((r, n) -> Map.of("attempt", r.getInt(1), "round", r.getInt(2), "body", json.readTree(r.getString(3)), "binding", r.getString(4),
            "changes", json.readTree(r.getString(5)))).list();
    return Map.of("proposals", proposals, "verdicts", verdicts, "timeline", timeline(id));
  }

  public List<Event> timeline(String id) {
    return db.sql("SELECT seq, actor, action, detail, at FROM audit_event WHERE incident_id = ? ORDER BY id").param(id)
        .query((r, n) -> new Event(r.getInt(1), r.getString(2), r.getString(3), r.getString(4), r.getString(5))).list();
  }

  private Summary summary(java.sql.ResultSet r) throws java.sql.SQLException {
    return new Summary(r.getString("id"), json.readTree(r.getString("symptom")), r.getString("state"), r.getString("detail"),
        r.getString("opened_at"), r.getString("updated_at"));
  }

  private static String sha256(String text) {
    try {
      return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8)));
    } catch (NoSuchAlgorithmException e) {
      throw new IllegalStateException(e);
    }
  }
}
