package dev.countersign.control.workflow;

import io.temporal.workflow.QueryMethod;
import io.temporal.workflow.SignalMethod;
import io.temporal.workflow.WorkflowInterface;
import io.temporal.workflow.WorkflowMethod;

@WorkflowInterface
public interface IncidentWorkflow {
  /** Returns the final state. */
  @WorkflowMethod
  String run(Messages.Start start);

  /** Says only "a decision was recorded, go and look". Any Temporal client can send this, so nothing in it is believed. */
  @SignalMethod
  void decisionRecorded();

  /** The hash of what is waiting for approval now, or an empty string. */
  @QueryMethod
  String awaiting();
}
