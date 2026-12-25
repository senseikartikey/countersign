package dev.countersign.control.workflow;

import io.temporal.activity.ActivityInterface;

/** Runs here. Every method may be called again after a crash, and must then change nothing further. */
@ActivityInterface
public interface ControlActivities {
  void moveTo(String incident, int seq, String state, String detail);

  void saveProposal(String incident, int attempt, Messages.Investigation investigation);

  /** Returns the binding: a hash of the patch, both bases, both results and the verifier's version. */
  String saveVerdict(String incident, int attempt, int round, Messages.Verification verification);

  /** The recorded answer for exactly this verdict, or null. The database is the only place an approval can come from. */
  Messages.Decision readDecision(String binding);

  void takeLock(String incident);

  void releaseLock(String incident);

  Messages.BaseCheck checkBases(Messages.Build build);

  void mergeCode(Messages.Build build);

  void mergeData(String incident, Messages.Build build);

  /** Puts both back. Safe to call when neither, one or both merges happened. */
  void undoMerge(String incident, Messages.Build build);
}
