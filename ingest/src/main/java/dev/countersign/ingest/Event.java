package dev.countersign.ingest;

import java.time.LocalDate;
import java.time.LocalDateTime;

/** One row of bronze.raw_ed_events. Names and order follow the table. */
public record Event(String eventId, String facilityCode, String encounterId, String patientKey, String eventType, LocalDateTime eventTsLocal,
    String acuityCode, String payerCode, String dispositionCode, LocalDate batchDate, LocalDateTime receivedAt) {}
