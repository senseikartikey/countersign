package dev.countersign.ingest;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class ContractTest {
  private static final String TRIAGE = """
      {"event_id":"LKS-1-1","facility_code":"LKS","encounter_id":"LKS-1","patient_key":"p1","event_type":"TRIAGE","event_ts_local":"2026-04-06T00:21:28",
       "acuity_code":"2","payer_code":null,"disposition_code":null,"batch_date":"2026-04-06","received_at":"2026-04-06T00:22:00"}""";

  private final Contract contract;

  ContractTest() throws Exception {
    contract = new Contract();
  }

  private Event read(String text) throws Contract.Broken {
    return contract.read(text.getBytes(StandardCharsets.UTF_8));
  }

  @Test
  void aCompleteEventIsRead() throws Exception {
    Event e = read(TRIAGE);
    assertThat(e.acuityCode()).isEqualTo("2");
    assertThat(e.payerCode()).isNull();
    assertThat(e.eventTsLocal()).hasToString("2026-04-06T00:21:28");
  }

  @Test
  void whatIsMalformedIsTurnedAwayWithAReason() {
    String[][] cases = {
        {"{not json", "not JSON"},
        {TRIAGE.replace("\"event_id\":\"LKS-1-1\",", ""), "event_id"},
        {TRIAGE.replace("\"acuity_code\":\"2\"", "\"acuity_code\":null"), "acuity_code"}, // a triage without a level
        {TRIAGE.replace("\"acuity_code\":\"2\"", "\"acuity_code\":2"), "acuity_code"},
        {TRIAGE.replace("TRIAGE", "LUNCH"), "event_type"},
        {TRIAGE.replace("T00:21:28", "T00:21:28Z"), "event_ts_local"}, // an offset would mean the hospital changed its clock rules
        {TRIAGE.replace("\"batch_date\":\"2026-04-06\"", "\"batch_date\":\"2026-02-30\""), "no such date"},
        {TRIAGE.replace("}", ",\"note\":\"x\"}"), "note"},
    };
    for (String[] c : cases) {
      assertThatThrownBy(() -> read(c[0])).isInstanceOf(Contract.Broken.class).hasMessageContaining(c[1]);
    }
    assertThatThrownBy(() -> contract.read(null)).isInstanceOf(Contract.Broken.class);
  }

  /** This is the point of the whole project: the faults it looks for all pass here. */
  @Test
  void aWellFormedLieGetsThrough() throws Exception {
    assertThat(read(TRIAGE.replace("\"acuity_code\":\"2\"", "\"acuity_code\":\"4\"")).acuityCode()).isEqualTo("4");
  }
}
