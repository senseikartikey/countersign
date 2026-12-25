package dev.countersign.ingest;

import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.ExponentialBackOff;

/** Reads hospital events from Kafka, turns away what breaks the contract, and adds the rest to the landing branch of the lake. */
@SpringBootApplication
@EnableConfigurationProperties(Ingest.Settings.class)
public class Ingest {
  static final String EVENTS = "ed.events";
  static final String DEAD = "ed.events.dead";

  @ConfigurationProperties("ingest")
  public record Settings(String nessie, String s3Endpoint, String s3Key, String s3Secret) {}

  public static void main(String[] args) {
    SpringApplication.run(Ingest.class, args);
  }

  @Bean
  NewTopic events() {
    return TopicBuilder.name(EVENTS).partitions(3).build();
  }

  @Bean
  NewTopic dead() {
    return TopicBuilder.name(DEAD).partitions(1).build();
  }

  /** If the lake is down, wait and try the same batch again for as long as it takes. Skipping it would lose patients. */
  @Bean
  DefaultErrorHandler keepTrying() {
    var backOff = new ExponentialBackOff(1000, 2);
    backOff.setMaxInterval(30_000);
    backOff.setMaxElapsedTime(Long.MAX_VALUE);
    return new DefaultErrorHandler(backOff);
  }
}
