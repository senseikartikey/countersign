package dev.countersign.ingest;

import com.networknt.schema.Error;
import com.networknt.schema.InputFormat;
import com.networknt.schema.Schema;
import com.networknt.schema.SchemaRegistry;
import com.networknt.schema.SpecificationVersion;
import java.io.IOException;
import java.io.InputStream;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeParseException;
import java.util.stream.Collectors;
import org.springframework.stereotype.Component;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** contracts/ed_event.schema.json, applied. An event is either readable and complete, or it is turned away with a reason. */
@Component
class Contract {
  static class Broken extends Exception {
    Broken(String reason) {
      super(reason);
    }
  }

  private final JsonMapper json = JsonMapper.builder().build();
  private final Schema schema;

  Contract() throws IOException {
    try (InputStream in = Contract.class.getResourceAsStream("/contracts/ed_event.schema.json")) {
      schema = SchemaRegistry.withDefaultDialect(SpecificationVersion.DRAFT_2020_12).getSchema(in, InputFormat.JSON);
    }
  }

  Event read(byte[] message) throws Broken {
    if (message == null) {
      throw new Broken("empty message");
    }
    JsonNode node;
    try {
      node = json.readTree(message);
    } catch (JacksonException e) {
      throw new Broken("not JSON");
    }
    var errors = schema.validate(node);
    if (!errors.isEmpty()) {
      throw new Broken(errors.stream().map(Error::toString).sorted().limit(3).collect(Collectors.joining("; ")));
    }
    try {
      return new Event(text(node, "event_id"), text(node, "facility_code"), text(node, "encounter_id"), text(node, "patient_key"),
          text(node, "event_type"), LocalDateTime.parse(text(node, "event_ts_local")), text(node, "acuity_code"), text(node, "payer_code"),
          text(node, "disposition_code"), LocalDate.parse(text(node, "batch_date")), LocalDateTime.parse(text(node, "received_at")));
    } catch (DateTimeParseException e) { // the right shape, but no such day: 2026-02-30
      throw new Broken("no such date or time: " + e.getParsedString());
    }
  }

  private static String text(JsonNode node, String field) {
    JsonNode value = node.get(field);
    return value == null || value.isNull() ? null : value.asString();
  }
}
