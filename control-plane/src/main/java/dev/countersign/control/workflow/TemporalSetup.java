package dev.countersign.control.workflow;

import dev.countersign.control.Settings;
import io.opentelemetry.api.OpenTelemetry;
import io.temporal.client.WorkflowClient;
import io.temporal.opentelemetry.OpenTelemetryPlugin;
import io.temporal.serviceclient.WorkflowServiceStubs;
import io.temporal.serviceclient.WorkflowServiceStubsOptions;
import io.temporal.worker.WorkerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("!test")
class TemporalSetup {
  static final String QUEUE = "control";

  /** Carries the trace into workflows and on to the Python workers, so that one incident is one trace. */
  @Bean
  OpenTelemetryPlugin traces(OpenTelemetry telemetry) {
    return OpenTelemetryPlugin.newBuilder().setOpenTelemetry(telemetry).setFlushOnWorkerFactoryShutdown(false).build();
  }

  @Bean(destroyMethod = "shutdown")
  WorkflowServiceStubs temporalService(Settings settings, OpenTelemetryPlugin traces) {
    return WorkflowServiceStubs.newServiceStubs(WorkflowServiceStubsOptions.newBuilder().setTarget(settings.temporal()).setPlugins(traces).build());
  }

  @Bean
  WorkflowClient temporalClient(WorkflowServiceStubs service) {
    return WorkflowClient.newInstance(service);
  }

  @Bean(initMethod = "start", destroyMethod = "shutdown")
  WorkerFactory workers(WorkflowClient client, ControlActivities activities) {
    var factory = WorkerFactory.newInstance(client);
    var worker = factory.newWorker(QUEUE);
    worker.registerWorkflowImplementationTypes(IncidentWorkflowImpl.class);
    worker.registerActivitiesImplementations(activities);
    return factory;
  }
}
