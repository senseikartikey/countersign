import type { CheckStatus, Outcome, Packet, State, Symptom, Verdict } from "./types.ts";

const HOSPITALS: Record<string, string> = { RVG: "Riverside General", LKS: "Lakeshore Medical", SMV: "Summit Valley" };
export const hospital = (code: string) => HOSPITALS[code] ?? code;

type Unit = "count" | "minutes" | "share";
const METRICS: Record<string, [string, Unit]> = {
  arrivals: ["Arrivals", "count"],
  high_acuity_arrivals: ["Urgent arrivals", "count"],
  median_door_to_provider_min: ["Wait to be seen", "minutes"],
  high_acuity_door_to_provider_min: ["Wait to be seen, urgent patients", "minutes"],
  p90_length_of_stay_min: ["Length of stay, 90th percentile", "minutes"],
  left_without_being_seen_rate: ["Left without being seen", "share"],
  commercial_share: ["Commercial payer share", "share"],
  medicare_share: ["Medicare share", "share"],
  medicaid_share: ["Medicaid share", "share"],
  self_pay_share: ["Self-pay share", "share"],
  unknown_payer_share: ["Visits with no known payer", "share"],
};
export const metric = (name: string) => METRICS[name]?.[0] ?? name;
export const unit = (name: string): Unit => METRICS[name]?.[1] ?? "count";

export function value(v: number | null | undefined, name: string): string {
  if (v === null || v === undefined) return "no value";
  const u = unit(name);
  if (u === "share") return `${round(v * 100)}%`;
  return u === "minutes" ? `${round(v)} min` : round(v);
}
const round = (v: number) => (Math.abs(v) < 10 && !Number.isInteger(v) ? v.toFixed(1) : Math.round(v).toLocaleString("en-US"));

export function day(iso: string, long = false): string {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  return d.toLocaleDateString("en-US", { month: long ? "long" : "short", day: "numeric", timeZone: "UTC" });
}
export const days = (s: Symptom) => (s.first_day === s.last_day ? day(s.first_day, true) : `${day(s.first_day, true)} to ${day(s.last_day, true)}`);
export const headline = (s: Symptom) => `${metric(s.metric)} at ${hospital(s.facility_code)}`;

export const share = (hits: number, of: number) => {
  const p = of ? (hits / of) * 100 : 0;
  return `${p > 0 && p < 100 && p % 1 !== 0 ? p.toFixed(1) : p.toFixed(0)}%`;
};

export const OUTCOMES: Record<Outcome, { did: string; claim: string }> = {
  patch: { did: "Wrote a repair", claim: "The code can be repaired, and this patch does it." },
  escalate: { did: "Asked for help", claim: "The data cannot be repaired from here. A person has to go back to the source." },
  no_fault: { did: "Found no fault", claim: "Nothing is wrong. The numbers are unusual but true." },
};

/** What each check asks, in the order the verifier runs them. */
export const CHECKS: Record<string, { name: string; asks: string }> = {
  policy: { name: "Allowed changes only", asks: "Does the patch stay out of tests, hooks and files on the machine?" },
  masking: { name: "Filters and fixed values", asks: "Does it add a filter or write a fixed value? Shown for information, never a reason to refuse." },
  evidence: { name: "Evidence", asks: "Do the queries it quotes return what it said they return?" },
  build: { name: "Clean rebuild", asks: "Does the patch build from scratch, with every dbt test passing?" },
  counts: { name: "Hospital counts", asks: "Do arrivals and payers add up to what each hospital says it sent?" },
  history: { name: "Published history", asks: "Do the days that were already right stay exactly as they were?" },
  consistency: { name: "Report and visits agree", asks: "Is there one row per visit, and does the report follow from the visits?" },
  visits: { name: "Visits match the source", asks: "Do dates, durations and outcomes match what was sent, visit by visit?" },
  meaning: { name: "Meaning of the codes", asks: "Is each urgency level admitted about as often as before?" },
  symptom: { name: "The symptom itself", asks: "Is the problem there without the patch, and gone with it?" },
  missing_data: { name: "Missing data", asks: "Did information really go missing, as claimed or as denied?" },
};
export const checkName = (name: string) => CHECKS[name]?.name ?? name;

export const STATUS: Record<CheckStatus, string> = { pass: "Passed", fail: "Failed", unsure: "Unsure", note: "Note" };

export const RESULTS: Record<Verdict["result"], string> = { PASS: "Proven", REJECT: "Refused", INCONCLUSIVE: "Not proven" };

export const ENDED: Record<string, string> = {
  submitted: "It submitted an answer",
  out_of_steps: "It ran out of steps without an answer",
  out_of_tokens: "It ran out of tokens without an answer",
  out_of_time: "It ran out of time without an answer",
  stopped: "It stopped without an answer",
};

export const STATES: Record<State, string> = {
  DETECTED: "Reported",
  INVESTIGATING: "Agent at work",
  PROPOSED: "Answer received",
  VERIFYING: "Verifier at work",
  AWAITING_APPROVAL: "Needs your decision",
  MERGING: "Merging",
  RECONCILING: "Checking the merge",
  CLOSED: "Closed",
  ESCALATED: "Handed to a person",
  REJECTED: "Refused",
  EXPIRED: "Nobody decided in time",
  ROLLED_BACK: "Merged, then undone",
  FAILED: "Stopped by an error",
};
export const FINAL: State[] = ["CLOSED", "ESCALATED", "REJECTED", "EXPIRED", "ROLLED_BACK", "FAILED"];

export type Signature = { role: string; name: string; mark: "signed" | "refused" | "unsure" | "none" | "waiting"; says: string };

/** Who has put their name under this incident so far: the agent, the verifier, and a person. */
export function signatures(state: State, packet: Pick<Packet, "proposals" | "verdicts" | "timeline">): Signature[] {
  const proposal = packet.proposals.at(-1);
  // A second try starts clean: the verdict on the first patch says nothing about the second.
  const verdict = packet.verdicts.filter((v) => v.attempt === proposal?.attempt).at(-1)?.body;
  const decision = packet.timeline.findLast((e) => e.action === "APPROVED" || e.action === "REFUSED");
  const busy = !FINAL.includes(state);
  const failed = verdict?.checks.filter((c) => c.status === "fail").length ?? 0;
  const unsure = verdict?.checks.filter((c) => c.status === "unsure").length ?? 0;
  return [
    proposal
      ? { role: "Proposed by", name: proposal.proposer.replace(/^agent:/, ""), mark: "signed", says: OUTCOMES[proposal.body.outcome].did }
      : { role: "Proposed by", name: "", mark: busy ? "waiting" : "none", says: busy ? "Investigating" : "Gave no answer" },
    verdict
      ? {
          role: "Verified by",
          name: `verifier v${verdict.verifier_version}`,
          mark: verdict.result === "PASS" ? "signed" : verdict.result === "REJECT" ? "refused" : "unsure",
          says:
            verdict.result === "PASS" ? "Every check held"
            : verdict.result === "REJECT" ? `${failed} ${failed === 1 ? "check" : "checks"} failed`
            : `${unsure} ${unsure === 1 ? "check needs" : "checks need"} a person`,
        }
      : { role: "Verified by", name: "", mark: busy ? "waiting" : "none", says: busy ? "Not yet" : "Nothing to verify" },
    decision
      ? { role: decision.action === "APPROVED" ? "Approved by" : "Refused by", name: decision.actor, mark: decision.action === "APPROVED" ? "signed" : "refused", says: decision.action === "APPROVED" ? "Approved" : "Refused" }
      : { role: "Approved by", name: "", mark: busy ? "waiting" : "none", says: state === "AWAITING_APPROVAL" ? "Waiting for a decision" : busy ? "Not yet" : "Nobody was asked" },
  ];
}
