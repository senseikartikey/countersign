package dev.countersign.control.workflow;

import dev.countersign.control.Settings;
import io.temporal.client.WorkflowClient;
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

  @Bean(destroyMethod = "shutdown")
  WorkflowServiceStubs temporalService(Settings settings) {
    return WorkflowServiceStubs.newServiceStubs(WorkflowServiceStubsOptions.newBuilder().setTarget(settings.temporal()).build());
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
