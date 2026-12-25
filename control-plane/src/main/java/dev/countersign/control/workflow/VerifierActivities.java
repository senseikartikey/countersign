package dev.countersign.control.workflow;

import io.temporal.activity.ActivityInterface;
import io.temporal.activity.ActivityMethod;

/** Runs in Python, on the "verifier" queue. A different process and identity from the agent. */
@ActivityInterface
public interface VerifierActivities {
  @ActivityMethod(name = "verify")
  Messages.Verification verify(Messages.VerifyRequest request);

  /** After the merge: is what `main` now holds what was verified? */
  @ActivityMethod(name = "reconcile")
  Messages.Reconciliation reconcile(Messages.Build build);

  @ActivityMethod(name = "discard")
  void discard(Messages.Build build);
}
