package dev.countersign.ingest;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.nio.charset.StandardCharsets;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

/**
 * At least once, on purpose. Kafka's position moves only after the batch is in the table, so a crash in between writes some events twice.
 * That is harmless: the pipeline keeps the first copy of each event_id, as it already must for the hospitals' own re-sends.
 */
@Component
class EventListener {
  private static final Logger LOG = LoggerFactory.getLogger(EventListener.class);

  private final Contract contract;
  private final Bronze bronze;
  private final KafkaTemplate<byte[], byte[]> kafka;
  private final MeterRegistry meters;
  private final ObservationRegistry observations;

  EventListener(Contract contract, Bronze bronze, KafkaTemplate<byte[], byte[]> kafka, MeterRegistry meters, ObservationRegistry observations) {
    this.contract = contract;
    this.bronze = bronze;
    this.kafka = kafka;
    this.meters = meters;
    this.observations = observations;
  }

  @KafkaListener(topics = Ingest.EVENTS)
  void receive(List<ConsumerRecord<byte[], byte[]>> batch) throws SQLException {
    Observation.createNotStarted("ingest batch", observations).observeChecked(() -> store(batch));
  }

  private void store(List<ConsumerRecord<byte[], byte[]>> batch) throws SQLException {
    var good = new ArrayList<Event>();
    var bad = new ArrayList<ProducerRecord<byte[], byte[]>>();
    for (var message : batch) {
      try {
        good.add(contract.read(message.value()));
      } catch (Contract.Broken e) {
        bad.add(refused(message, e.getMessage()));
      }
    }
    try {
      bronze.append(good);
    } catch (SQLException e) { // Kafka's client retries without a word, so say it here
      meters.counter("ingest.failed.writes").increment();
      LOG.warn("{} events could not be stored and will be tried again: {}", good.size(), String.valueOf(e.getMessage()).lines().findFirst().orElse(""));
      throw e;
    }
    // Wait until Kafka has them. Otherwise a crash could lose a refused event without a trace.
    CompletableFuture.allOf(bad.stream().map(kafka::send).toArray(CompletableFuture[]::new)).join();
    meters.counter("ingest.events", "result", "accepted").increment(good.size());
    meters.counter("ingest.events", "result", "refused").increment(bad.size());
    LOG.info("{} events stored, {} refused", good.size(), bad.size());
  }

  /** The message exactly as it came, with the reason and the place it came from in the headers. */
  private static ProducerRecord<byte[], byte[]> refused(ConsumerRecord<byte[], byte[]> message, String reason) {
    var out = new ProducerRecord<>(Ingest.DEAD, message.key(), message.value());
    out.headers().add("reason", reason.getBytes(StandardCharsets.UTF_8));
    out.headers().add("origin", (message.topic() + "-" + message.partition() + "@" + message.offset()).getBytes(StandardCharsets.UTF_8));
    return out;
  }
}
