package dev.countersign.control;

import java.nio.file.Path;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("countersign")
public record Settings(
    String temporal, String nessie, Path pipelineRepo, Path transcripts, Duration approvalWindow, String approverPassword, String viewerPassword) {}
