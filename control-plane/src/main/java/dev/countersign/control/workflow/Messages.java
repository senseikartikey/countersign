package dev.countersign.control.workflow;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

/** What the workflow exchanges with the Python workers. Bodies follow contracts/*.schema.json. */
public final class Messages {
  private Messages() {}

  public record Start(Map<String, Object> incident, long approvalSeconds) {
    public String id() {
      return (String) incident.get("id");
    }
  }

  /** `failedChecks` are names only. Telling the agent more would let it tune a patch to the verifier. */
  public record InvestigateRequest(
      Map<String, Object> incident, int attempt, @JsonProperty("failed_checks") List<String> failedChecks) {}

  /** `proposal` is null when the agent ran out of budget. */
  @JsonIgnoreProperties(ignoreUnknown = true)
  public record Investigation(String ended, String proposer, Map<String, Object> proposal) {}

  public record VerifyRequest(Map<String, Object> incident, Map<String, Object> proposal, int attempt, int round) {}

  /** The verifier's own rebuild. For a patch, the merge uses exactly these two commits. */
  @JsonIgnoreProperties(ignoreUnknown = true)
  public record Build(
      @JsonProperty("code_base") String codeBase,
      @JsonProperty("code_commit") String codeCommit,
      @JsonProperty("data_base") String dataBase,
      @JsonProperty("data_commit") String dataCommit,
      @JsonProperty("data_branch") String dataBranch) {}

  /** `changes` is only for people to look at: the numbers before and after the rebuild. It may be null. */
  @JsonIgnoreProperties(ignoreUnknown = true)
  public record Verification(Map<String, Object> verdict, Build build, Map<String, Object> changes) {
    public String result() {
      return (String) verdict.get("result");
    }

    @SuppressWarnings("unchecked")
    public List<String> failedChecks() {
      return ((List<Map<String, Object>>) verdict.get("checks"))
          .stream().filter(c -> "fail".equals(c.get("status"))).map(c -> (String) c.get("name")).toList();
    }
  }

  @JsonIgnoreProperties(ignoreUnknown = true)
  public record Reconciliation(boolean ok, String detail) {}

  public record Decision(String binding, String approver, boolean approved, String note) {}

  /** Null `moved` means both bases were still where the verdict said. */
  public record BaseCheck(String moved) {}
}
