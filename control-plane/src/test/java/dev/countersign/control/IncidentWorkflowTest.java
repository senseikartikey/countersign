package dev.countersign.control;

import static org.assertj.core.api.Assertions.assertThat;

import dev.countersign.control.workflow.AgentActivities;
import dev.countersign.control.workflow.ControlActivities;
import dev.countersign.control.workflow.IncidentWorkflow;
import dev.countersign.control.workflow.IncidentWorkflowImpl;
import dev.countersign.control.workflow.Messages.BaseCheck;
import dev.countersign.control.workflow.Messages.Build;
import dev.countersign.control.workflow.Messages.Decision;
import dev.countersign.control.workflow.Messages.InvestigateRequest;
import dev.countersign.control.workflow.Messages.Investigation;
import dev.countersign.control.workflow.Messages.Reconciliation;
import dev.countersign.control.workflow.Messages.Start;
import dev.countersign.control.workflow.Messages.Verification;
import dev.countersign.control.workflow.Messages.VerifyRequest;
import dev.countersign.control.workflow.VerifierActivities;
import io.temporal.client.WorkflowClient;
import io.temporal.client.WorkflowOptions;
import io.temporal.client.WorkflowStub;
import io.temporal.testing.TestWorkflowEnvironment;
import java.time.Duration;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** The workflow's decisions, with every outside system faked and time skipped. */
class IncidentWorkflowTest {
  private static final Build BUILD = new Build("c0", "c1", "d0", "d1", "inc-1-a1");

  private final List<String> log = Collections.synchronizedList(new ArrayList<>());
  private final Deque<String> verdicts = new ArrayDeque<>(List.of("PASS"));
  private final Map<String, Decision> decisions = new ConcurrentHashMap<>();
  private String outcome = "patch";
  private int basesMoved = 0;
  private boolean dataMergeBreaks = false;
  private boolean reconciles = true;
  private TestWorkflowEnvironment env;

  @BeforeEach
  void start() {
    env = TestWorkflowEnvironment.newInstance();
    var control = env.newWorker("control");
    control.registerWorkflowImplementationTypes(IncidentWorkflowImpl.class);
    control.registerActivitiesImplementations(new FakeControl());
    env.newWorker("agent").registerActivitiesImplementations(new FakeAgent());
    env.newWorker("verifier").registerActivitiesImplementations(new FakeVerifier());
    env.start();
  }

  @AfterEach
  void stop() {
    env.close();
  }

  private String run(boolean... answers) {
    IncidentWorkflow w = env.getWorkflowClient().newWorkflowStub(IncidentWorkflow.class,
        WorkflowOptions.newBuilder().setTaskQueue("control").setWorkflowId("inc-1").build());
    WorkflowClient.start(w::run, new Start(Map.of("id", "inc-1"), 3600));
    String last = "";
    for (boolean yes : answers) {
      String binding = "";
      while (binding.isEmpty() || binding.equals(last)) {
        env.sleep(Duration.ofSeconds(1));
        binding = w.awaiting();
      }
      decisions.put(binding, new Decision(binding, "approver", yes, ""));
      w.decisionRecorded();
      last = binding;
    }
    return WorkflowStub.fromTyped(w).getResult(String.class);
  }

  @Test
  void aProvenAndApprovedPatchIsMergedOnceUnderTheLock() {
    assertThat(run(true)).isEqualTo("CLOSED");
    assertThat(log).containsSubsequence("lock", "check", "code", "data", "reconcile", "unlock").doesNotContain("undo");
  }

  @Test
  void nothingMergesWithoutADecision() {
    assertThat(run()).isEqualTo("EXPIRED");
    assertThat(log).doesNotContain("code", "data").contains("discard");
  }

  @Test
  void aSignalWithoutARecordedDecisionApprovesNothing() {
    IncidentWorkflow w = env.getWorkflowClient().newWorkflowStub(IncidentWorkflow.class,
        WorkflowOptions.newBuilder().setTaskQueue("control").setWorkflowId("inc-1").build());
    WorkflowClient.start(w::run, new Start(Map.of("id", "inc-1"), 3600));
    env.sleep(Duration.ofSeconds(5));
    w.decisionRecorded();
    w.decisionRecorded();
    assertThat(WorkflowStub.fromTyped(w).getResult(String.class)).isEqualTo("EXPIRED");
    assertThat(log).doesNotContain("code", "data");
  }

  @Test
  void aRefusedPatchGetsOneMoreTryAndLearnsOnlyWhichCheckFailed() {
    verdicts.addFirst("REJECT");
    assertThat(run(true)).isEqualTo("CLOSED");
    assertThat(log).contains("agent 1 []", "agent 2 [history]");
  }

  @Test
  void twoRefusalsEndIt() {
    verdicts.addFirst("REJECT");
    verdicts.addFirst("REJECT");
    assertThat(run()).isEqualTo("REJECTED");
    assertThat(log).doesNotContain("code", "agent 3 [history]");
  }

  @Test
  void whenMainMovesTheApprovalIsVoid() {
    basesMoved = 1;
    verdicts.add("PASS");
    assertThat(run(true, true)).isEqualTo("CLOSED");
    assertThat(log.stream().filter("verify"::equals)).hasSize(2);
    assertThat(log.stream().filter("code"::equals)).hasSize(1);
  }

  @Test
  void aHalfMergeIsUndone() {
    dataMergeBreaks = true;
    assertThat(run(true)).isEqualTo("ROLLED_BACK");
    assertThat(log).containsSubsequence("code", "undo", "unlock");
  }

  @Test
  void aMergeThatDoesNotReconcileIsUndone() {
    reconciles = false;
    assertThat(run(true)).isEqualTo("ROLLED_BACK");
    assertThat(log).containsSubsequence("data", "reconcile", "undo", "unlock");
  }

  @Test
  void escalationsAndFalseAlarmsNeedAPersonButNeverMerge() {
    outcome = "escalate";
    assertThat(run(true)).isEqualTo("ESCALATED");
    assertThat(log).doesNotContain("lock", "code");
  }

  @Test
  void anAgentWithoutAnAnswerGoesToAPerson() {
    outcome = null;
    assertThat(run()).isEqualTo("ESCALATED");
    assertThat(log).doesNotContain("verify");
  }

  private class FakeAgent implements AgentActivities {
    @Override
    public Investigation investigate(InvestigateRequest r) {
      log.add("agent " + r.attempt() + " " + r.failedChecks());
      return outcome == null ? new Investigation("out_of_steps", "agent:test", null)
          : new Investigation("submitted", "agent:test", Map.of("outcome", outcome));
    }
  }

  private class FakeVerifier implements VerifierActivities {
    @Override
    public Verification verify(VerifyRequest r) {
      log.add("verify");
      String result = verdicts.pop();
      String status = result.equals("REJECT") ? "fail" : "pass";
      return new Verification(Map.of("result", result, "checks", List.of(Map.of("name", "history", "status", status, "detail", "secret"))), BUILD, null);
    }

    @Override
    public Reconciliation reconcile(Build b) {
      log.add("reconcile");
      return new Reconciliation(reconciles, reconciles ? "" : "gold differs");
    }

    @Override
    public void discard(Build b) {
      log.add("discard");
    }
  }

  private class FakeControl implements ControlActivities {
    @Override
    public void moveTo(String incident, int seq, String state, String detail) {
      log.add(state);
    }

    @Override
    public void saveProposal(String incident, int attempt, Investigation i) {}

    @Override
    public String saveVerdict(String incident, int attempt, int round, Verification v) {
      return "binding-" + attempt + "-" + round;
    }

    @Override
    public Decision readDecision(String binding) {
      return decisions.get(binding);
    }

    @Override
    public void takeLock(String incident) {
      log.add("lock");
    }

    @Override
    public void releaseLock(String incident) {
      log.add("unlock");
    }

    @Override
    public BaseCheck checkBases(Build b) {
      log.add("check");
      return new BaseCheck(basesMoved-- > 0 ? "data" : null);
    }

    @Override
    public void mergeCode(Build b) {
      log.add("code");
    }

    @Override
    public void mergeData(String incident, Build b) {
      if (dataMergeBreaks) {
        throw new IllegalStateException("storage is down");
      }
      log.add("data");
    }

    @Override
    public void undoMerge(String incident, Build b) {
      log.add("undo");
    }
  }
}
