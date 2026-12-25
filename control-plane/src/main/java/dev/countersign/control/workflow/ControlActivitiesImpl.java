package dev.countersign.control.workflow;

import dev.countersign.control.merge.DataCatalog;
import dev.countersign.control.merge.PipelineRepo;
import dev.countersign.control.store.IncidentStore;
import org.springframework.stereotype.Component;

@Component
public class ControlActivitiesImpl implements ControlActivities {
  private final IncidentStore store;
  private final PipelineRepo code;
  private final DataCatalog data;

  public ControlActivitiesImpl(IncidentStore store, PipelineRepo code, DataCatalog data) {
    this.store = store;
    this.code = code;
    this.data = data;
  }

  @Override
  public void moveTo(String incident, int seq, String state, String detail) {
    store.moveTo(incident, seq, state, detail);
  }

  @Override
  public void saveProposal(String incident, int attempt, Messages.Investigation investigation) {
    store.saveProposal(incident, attempt, investigation.proposer(), investigation.proposal());
  }

  @Override
  public String saveVerdict(String incident, int attempt, int round, Messages.Verification verification) {
    return store.saveVerdict(incident, attempt, round, verification);
  }

  @Override
  public Messages.Decision readDecision(String binding) {
    return store.findDecision(binding).orElse(null);
  }

  @Override
  public void takeLock(String incident) {
    if (!store.takeLock(incident)) {
      throw new IllegalStateException("another incident is merging"); // Temporal tries again
    }
  }

  @Override
  public void releaseLock(String incident) {
    store.releaseLock(incident);
  }

  @Override
  public Messages.BaseCheck checkBases(Messages.Build build) {
    if (!code.head().equals(build.codeBase())) {
      return new Messages.BaseCheck("code");
    }
    return new Messages.BaseCheck(data.head().equals(build.dataBase()) ? null : "data");
  }

  @Override
  public void mergeCode(Messages.Build build) {
    code.move(build.codeBase(), build.codeCommit());
  }

  @Override
  public void mergeData(String incident, Messages.Build build) {
    data.merge(build.dataBranch(), build.dataCommit(), build.dataBase(), label(incident, build));
  }

  @Override
  public void undoMerge(String incident, Messages.Build build) {
    data.undo(build.dataBase(), label(incident, build));
    code.move(build.codeCommit(), build.codeBase());
  }

  private static String label(String incident, Messages.Build build) {
    return "countersign " + incident + " " + build.dataCommit();
  }
}
