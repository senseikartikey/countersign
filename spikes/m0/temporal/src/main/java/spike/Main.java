package spike;

import io.temporal.activity.ActivityInterface;
import io.temporal.activity.ActivityMethod;
import io.temporal.activity.ActivityOptions;
import io.temporal.client.WorkflowClient;
import io.temporal.client.WorkflowOptions;
import io.temporal.serviceclient.WorkflowServiceStubs;
import io.temporal.worker.WorkerFactory;
import io.temporal.workflow.Workflow;
import io.temporal.workflow.WorkflowInterface;
import io.temporal.workflow.WorkflowMethod;
import java.time.Duration;
import java.util.List;

/** Java owns the workflow; the activity it calls is implemented in Python on another task queue. */
public class Main {
  public record Request(String incidentId, int attempt) {}
  public record Verdict(String incidentId, String verdict, List<String> failedChecks, int activityAttempt) {}

  @ActivityInterface
  public interface Verifier {
    @ActivityMethod(name = "verify") Verdict verify(Request r);
  }

  @WorkflowInterface
  public interface IncidentWorkflow { @WorkflowMethod Verdict run(Request r); }

  public static class IncidentWorkflowImpl implements IncidentWorkflow {
    private final Verifier verifier = Workflow.newActivityStub(Verifier.class,
        ActivityOptions.newBuilder().setTaskQueue("verifier-py")
            .setStartToCloseTimeout(Duration.ofSeconds(60))
            .setHeartbeatTimeout(Duration.ofSeconds(3)).build());
    @Override public Verdict run(Request r) { return verifier.verify(r); }
  }

  public static void main(String[] a) {
    var client = WorkflowClient.newInstance(WorkflowServiceStubs.newLocalServiceStubs());
    var factory = WorkerFactory.newInstance(client);
    factory.newWorker("control-java").registerWorkflowImplementationTypes(IncidentWorkflowImpl.class);
    factory.start();
    var id = "spike-" + System.currentTimeMillis();
    var wf = client.newWorkflowStub(IncidentWorkflow.class,
        WorkflowOptions.newBuilder().setTaskQueue("control-java").setWorkflowId(id).build());
    System.out.println("RESULT " + wf.run(new Request("inc-0001", 1)));
    System.exit(0);
  }
}
