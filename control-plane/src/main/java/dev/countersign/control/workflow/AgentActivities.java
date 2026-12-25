package dev.countersign.control.workflow;

import io.temporal.activity.ActivityInterface;
import io.temporal.activity.ActivityMethod;

/** Runs in Python, on the "agent" queue. */
@ActivityInterface
public interface AgentActivities {
  @ActivityMethod(name = "investigate")
  Messages.Investigation investigate(Messages.InvestigateRequest request);
}
