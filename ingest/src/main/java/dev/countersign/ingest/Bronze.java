package dev.countersign.ingest;

import dev.countersign.ingest.Ingest.Settings;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import org.duckdb.DuckDBConnection;
import org.springframework.stereotype.Component;

/** Adds events to the Iceberg table on the landing branch, never on main (ADR 0003). One call is one commit in Nessie: all of the batch arrives, or none of it. */
@Component
class Bronze {
  private final Settings settings;
  private Connection lake;

  Bronze(Settings settings) {
    this.settings = settings;
  }

  void append(List<Event> events) throws SQLException {
    if (events.isEmpty()) {
      return;
    }
    try {
      write(events);
    } catch (SQLException e) {
      close(); // start clean next time
      throw e;
    }
  }

  private void write(List<Event> events) throws SQLException {
    if (lake == null) {
      lake = open();
    }
    try (Statement s = lake.createStatement()) {
      s.execute("""
          CREATE OR REPLACE TEMP TABLE batch (event_id VARCHAR, facility_code VARCHAR, encounter_id VARCHAR, patient_key VARCHAR, event_type VARCHAR,
            event_ts_local TIMESTAMP, acuity_code VARCHAR, payer_code VARCHAR, disposition_code VARCHAR, batch_date DATE, received_at TIMESTAMP)""");
      try (var rows = lake.unwrap(DuckDBConnection.class).createAppender("temp", "main", "batch")) {
        for (Event e : events) {
          rows.beginRow();
          rows.append(e.eventId()).append(e.facilityCode()).append(e.encounterId()).append(e.patientKey()).append(e.eventType())
              .append(e.eventTsLocal()).append(e.acuityCode()).append(e.payerCode()).append(e.dispositionCode())
              .append(e.batchDate()).append(e.receivedAt());
          rows.endRow();
        }
      }
      s.execute("INSERT INTO lake.bronze.raw_ed_events SELECT * FROM batch");
    }
  }

  private Connection open() throws SQLException {
    Connection c = DriverManager.getConnection("jdbc:duckdb:");
    try (Statement s = c.createStatement()) {
      s.execute("INSTALL iceberg; LOAD iceberg; INSTALL httpfs; LOAD httpfs");
      s.execute("SET iceberg_use_metadata_log = false"); // the same workaround as in lake/tables.py
      s.execute("CREATE SECRET lake (TYPE s3, KEY_ID '%s', SECRET '%s', REGION 'us-east-1', ENDPOINT '%s', URL_STYLE 'path', USE_SSL false)"
          .formatted(settings.s3Key(), settings.s3Secret(), settings.s3Endpoint()));
      s.execute("ATTACH '' AS lake (TYPE iceberg, ENDPOINT '%s/iceberg/landing', AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none')"
          .formatted(settings.nessie()));
      return c;
    } catch (SQLException e) {
      c.close();
      throw e;
    }
  }

  private void close() {
    try (Connection c = lake) {
      lake = null;
    } catch (SQLException ignored) {
      // it is being thrown away
    }
  }
}
