package dev.countersign.control.workflow;

import dev.countersign.control.workflow.Messages.Build;
import dev.countersign.control.workflow.Messages.Decision;
import dev.countersign.control.workflow.Messages.InvestigateRequest;
import dev.countersign.control.workflow.Messages.Investigation;
import dev.countersign.control.workflow.Messages.Start;
import dev.countersign.control.workflow.Messages.Verification;
import dev.countersign.control.workflow.Messages.VerifyRequest;
import io.temporal.activity.ActivityOptions;
import io.temporal.common.RetryOptions;
import io.temporal.failure.ActivityFailure;
import io.temporal.workflow.Workflow;
import java.time.Duration;
import java.util.List;
import java.util.Map;

/** One incident, from symptom to a proven change on main, or to a stop that a person can see. */
public class IncidentWorkflowImpl implements IncidentWorkflow {
  static final int AGENT_ATTEMPTS = 2;
  static final int VERIFY_ROUNDS = 3; // how often main may move under an approval before we give up

  private final AgentActivities agent =
      Workflow.newActivityStub(AgentActivities.class, options("agent", Duration.ofMinutes(20), Duration.ofSeconds(60), 3));
  private final VerifierActivities verifier =
      Workflow.newActivityStub(VerifierActivities.class, options("verifier", Duration.ofMinutes(10), Duration.ofSeconds(60), 5));
  private final ControlActivities control =
      Workflow.newActivityStub(ControlActivities.class, options("control", Duration.ofSeconds(20), null, 20));
  // Waits its turn for as long as it takes: another incident may be merging.
  private final ControlActivities patient =
      Workflow.newActivityStub(ControlActivities.class, options("control", Duration.ofSeconds(20), null, 0));

  private String id;
  private int seq = 0;
  private String awaiting = "";
  private boolean told = false;

  private static ActivityOptions options(String queue, Duration timeout, Duration heartbeat, int attempts) {
    var retry = RetryOptions.newBuilder().setInitialInterval(Duration.ofSeconds(1)).setMaximumInterval(Duration.ofSeconds(20))
        .setMaximumAttempts(attempts).build();
    var o = ActivityOptions.newBuilder().setTaskQueue(queue).setStartToCloseTimeout(timeout).setRetryOptions(retry);
    return (heartbeat == null ? o : o.setHeartbeatTimeout(heartbeat)).build();
  }

  @Override
  public String run(Start start) {
    id = start.id();
    try {
      return work(start);
    } catch (ActivityFailure e) {
      return end("FAILED", "a step kept failing: " + e.getActivityType());
    }
  }

  private String work(Start start) {
    List<String> failed = List.of();
    for (int attempt = 1; attempt <= AGENT_ATTEMPTS; attempt++) {
      move("INVESTIGATING", attempt == 1 ? "" : "second try; failed checks: " + String.join(", ", failed));
      Investigation found = agent.investigate(new InvestigateRequest(start.incident(), attempt, failed));
      if (found.proposal() == null) {
        return end("ESCALATED", "the agent stopped without an answer: " + found.ended());
      }
      control.saveProposal(id, attempt, found);
      move("PROPOSED", (String) found.proposal().get("outcome"));

      String done = proveAndMerge(start, found.proposal(), attempt);
      if (done != null) {
        return done;
      }
      failed = lastFailed;
    }
    return end("REJECTED", "the verifier refused every try");
  }

  private List<String> lastFailed = List.of();

  /** Returns the final state, or null when the verifier refused and the agent may try again. */
  private String proveAndMerge(Start start, Map<String, Object> proposal, int attempt) {
    for (int round = 1; round <= VERIFY_ROUNDS; round++) {
      move("VERIFYING", round == 1 ? "" : "again, because main moved");
      Verification checked = verifier.verify(new VerifyRequest(start.incident(), proposal, attempt, round));
      String binding = control.saveVerdict(id, attempt, round, checked);
      if ("REJECT".equals(checked.result())) {
        lastFailed = checked.failedChecks();
        drop(checked.build());
        return null;
      }

      Decision decision = waitForDecision(binding, checked.result(), start.approvalSeconds());
      if (decision == null) {
        drop(checked.build());
        return end("EXPIRED", "nobody decided in time");
      }
      if (!decision.approved()) {
        drop(checked.build());
        return end("REJECTED", "by " + decision.approver());
      }
      if (!"patch".equals(proposal.get("outcome"))) {
        return "escalate".equals(proposal.get("outcome")) ? end("ESCALATED", "confirmed by " + decision.approver())
            : end("CLOSED", "no fault, confirmed by " + decision.approver());
      }
      String merged = merge(checked.build());
      drop(checked.build());
      if (merged != null) {
        return merged;
      }
    }
    return end("FAILED", "main kept moving while the change was being approved");
  }

  private Decision waitForDecision(String binding, String result, long seconds) {
    awaiting = binding;
    move("AWAITING_APPROVAL", result);
    long deadline = Workflow.currentTimeMillis() + seconds * 1000;
    Decision decision = null;
    while (decision == null) {
      long left = deadline - Workflow.currentTimeMillis();
      boolean woken = left > 0 && Workflow.await(Duration.ofMillis(left), () -> told);
      told = false;
      decision = control.readDecision(binding); // also at the deadline, in case the signal was lost
      if (!woken) {
        break;
      }
    }
    awaiting = "";
    return decision;
  }

  /** Two systems, no shared transaction: lock, check, merge both, check again, and undo both if anything is off. */
  private String merge(Build build) {
    patient.takeLock(id);
    try {
      if (control.checkBases(build).moved() != null) {
        return null;
      }
      move("MERGING", "");
      String problem;
      try {
        control.mergeCode(build);
        control.mergeData(id, build);
        move("RECONCILING", "");
        var result = verifier.reconcile(build);
        problem = result.ok() ? null : result.detail();
      } catch (ActivityFailure e) {
        problem = "a step kept failing: " + e.getActivityType();
      }
      if (problem == null) {
        return end("CLOSED", "merged");
      }
      patient.undoMerge(id, build); // never give up halfway
      return end("ROLLED_BACK", problem);
    } finally {
      patient.releaseLock(id);
    }
  }

  private void drop(Build build) {
    if (build != null) {
      verifier.discard(build);
    }
  }

  private void move(String state, String detail) {
    patient.moveTo(id, ++seq, state, detail);
  }

  private String end(String state, String detail) {
    move(state, detail);
    return state;
  }

  @Override
  public void decisionRecorded() {
    told = true;
  }

  @Override
  public String awaiting() {
    return awaiting;
  }
}
