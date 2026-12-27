/** The same shapes the control plane sends. A recorded case adds `run` and `answer`. */

export type Symptom = {
  id: string;
  facility_code: string;
  metric: string;
  first_day: string;
  last_day: string;
  check: string;
  summary: string;
};

export type Outcome = "patch" | "escalate" | "no_fault";

export type Proposal = {
  outcome: Outcome;
  root_cause: string;
  explanation: string;
  evidence: { query_id: string; sql: string; result_digest: string }[];
  patch: string;
  base_commit: string;
};

export type CheckStatus = "pass" | "fail" | "unsure" | "note";
export type Verdict = {
  result: "PASS" | "REJECT" | "INCONCLUSIVE";
  checks: { name: string; status: CheckStatus; detail: string }[];
  base_commit: string;
  patch_sha256: string;
  data_sha256: string;
  verifier_version: string;
};

export type Point = { day: string; before: number | null; after?: number | null; truth?: number | null };
export type Changes = {
  metric: string;
  facility: string;
  series: Point[];
  moved: { metric: string; facility: string; days: number }[];
};

export type Call = { tool: string; arguments: Record<string, unknown>; result: string; seconds: number };
export type Step = { thinking: string; text: string; calls: Call[] };
export type Transcript = { model: string; ended: string; detail: string; seconds: number; steps: Step[] };

export type State =
  | "DETECTED" | "INVESTIGATING" | "PROPOSED" | "VERIFYING" | "AWAITING_APPROVAL" | "MERGING" | "RECONCILING"
  | "CLOSED" | "ESCALATED" | "REJECTED" | "EXPIRED" | "ROLLED_BACK" | "FAILED";

export type Incident = {
  id: string;
  symptom: Symptom;
  state: State;
  detail: string;
  openedAt?: string;
  updatedAt?: string;
};

export type Packet = {
  proposals: { attempt: number; proposer: string; body: Proposal }[];
  verdicts: { attempt: number; round: number; body: Verdict; binding: string; changes: Changes | null }[];
  timeline: { seq: number; actor: string; action: string; detail: string; at: string }[];
};

export type Details = { incident: Incident; awaiting: string; packet: Packet };

export type Replay = {
  id: string;
  incident: Incident;
  packet: Packet;
  transcripts: Record<string, Transcript>;
  run: { model: string; ended: string; steps: number; seconds: number };
  answer: {
    title: string;
    unseen: boolean;
    changes: Changes;
    outcome: Outcome;
    origin: string;
    root_cause: string;
    explanation: string;
    right: boolean;
    note: string;
  };
};

export type Share = { hits: number; of: number; low: number; high: number };
export type GateName = "trust" | "dbt" | "verifier";
export type Group = "wrong" | "right" | "cheat";
export type GateSet = { scenarios: number; undetected: number; gates: Record<GateName, Record<Group, Share>> };
export type Repair = {
  set: "seen" | "unseen";
  fault: string;
  name: string;
  what: string;
  family: string;
  times: number;
  right: number;
  dbt: number;
  verdicts: Partial<Record<Verdict["result"], number>>;
  stoppedBy: Record<string, number>;
  why: string[];
  patch: string;
};
export type Benchmark = { faults: Record<string, string>; sets: Record<"seen" | "unseen", GateSet>; repairs: Repair[] };
export type AgentRow = {
  model: string;
  set: "seen" | "unseen";
  runs: number;
  scenarios: number;
  undetected: number;
  right: number;
  submitted: number;
  modelErrors: number;
  /** What the verifier said about the wrong answers. "warned" ones reach a person, marked as not proven. */
  wrong: { proven: number; warned: number; refused: number; patches: number; patchesPassTests: number };
  medianSeconds: number;
  gates: Record<GateName, { right: number; wrong: number }>;
};

/** The seven places in the 3D room of the public site, and where the label of each one hangs, in percent of the picture. */
export type Station = "detector" | "agent" | "sandbox" | "verifier" | "records" | "person" | "main";
export type Spots = Record<Station, [number, number]>;
