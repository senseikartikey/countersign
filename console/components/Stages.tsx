import type { Changes, Incident, Packet, Proposal, Transcript, Verdict } from "@/lib/types";
import { CHECKS, ENDED, OUTCOMES, RESULTS, STATUS, checkName, hospital, metric } from "@/lib/words";
import { AgentSteps } from "./AgentSteps";
import { Diff } from "./Diff";
import { Prop } from "./Prop";
import { SymptomChart } from "./SymptomChart";

/** The parts of an incident, shared by the recorded cases and the live console. */

export function Investigation({ transcript, attempt, tries }: { transcript: Transcript; attempt: number; tries: number }) {
  const minutes = transcript.seconds / 60;
  return (
    <section className="copy agent stage">
      <Prop of="agent" />
      <h2>What the agent did{tries > 1 ? `, try ${attempt}` : ""}</h2>
      <p className="muted">
        {ENDED[transcript.ended] ?? transcript.ended} after {transcript.steps.length} steps and{" "}
        {minutes < 1 ? `${Math.max(1, Math.round(transcript.seconds))} seconds` : `${minutes.toFixed(1)} minutes`}. Open a step to read what it was thinking.
      </p>
      <AgentSteps transcript={transcript} />
    </section>
  );
}

export function Proposed({ proposal, changes, incident }: { proposal: Proposal; changes: Changes | null; incident: Incident }) {
  return (
    <section className="copy agent stage">
      <h2>What it proposes</h2>
      <p className="lede">{OUTCOMES[proposal.outcome].claim}</p>
      <div className="prose"><p className="small muted">In the agent&rsquo;s own words, which may be wrong:</p><p>{proposal.explanation}</p></div>
      {proposal.patch && <Diff patch={proposal.patch} />}
      {proposal.patch && changes && (
        <>
          <SymptomChart changes={changes} symptom={incident.symptom} show={["before", "after"]} />
          <Moved changes={changes} />
        </>
      )}
      <details className="more">
        <summary>{proposal.evidence.length} quoted {proposal.evidence.length === 1 ? "query" : "queries"}</summary>
        <div className="stack" style={{ gap: 8 }}>{proposal.evidence.map((e, i) => <pre key={i} tabIndex={0}>{e.sql}</pre>)}</div>
      </details>
    </section>
  );
}

function Moved({ changes }: { changes: Changes }) {
  if (!changes.moved.length) return <p>The patch changes no number in the report.</p>;
  return (
    <details className="more">
      <summary>Every number in the report that the patch changes</summary>
      <div className="scroll">
        <table>
          <thead><tr><th scope="col">Number</th><th scope="col">Hospital</th><th scope="col" className="num">Days changed</th></tr></thead>
          <tbody>{changes.moved.map((m) => <tr key={m.metric + m.facility}><td>{metric(m.metric)}</td><td>{hospital(m.facility)}</td><td className="num">{m.days}</td></tr>)}</tbody>
        </table>
      </div>
    </details>
  );
}

const MEANS: Record<Verdict["result"], string> = {
  PASS: "Every check held, so a person may approve it.",
  REJECT: "At least one check failed. Nobody can approve this, not even by mistake.",
  INCONCLUSIVE: "Nothing failed, but something needs a person’s judgement.",
};

export function Verified({ verdict }: { verdict: Verdict }) {
  return (
    <section className="copy verifier stage">
      <Prop of="verifier" />
      <h2>What the verifier found</h2>
      <p className="lede">{RESULTS[verdict.result]}. {MEANS[verdict.result]}</p>
      <ul className="checks">
        {verdict.checks.map((c) => (
          <li key={c.name}>
            <span className={`badge ${c.status}`}>{STATUS[c.status]}</span>
            <div>
              <p><span className="name">{checkName(c.name)}.</span> <span className="muted">{CHECKS[c.name]?.asks}</span></p>
              <p className="detail small">{c.detail}</p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function Attempts({ incident, packet, transcripts }: { incident: Incident; packet: Packet; transcripts: Record<string, Transcript> }) {
  const tries = [...new Set([...Object.keys(transcripts).map(Number), ...packet.proposals.map((p) => p.attempt)])].sort((a, b) => a - b);
  return tries.map((n) => {
    const proposal = packet.proposals.find((p) => p.attempt === n)?.body;
    const verdict = packet.verdicts.filter((v) => v.attempt === n).at(-1);
    const transcript = transcripts[n];
    return (
      <div key={n} className="stage-group">
        {transcript && <Investigation transcript={transcript} attempt={n} tries={tries.length} />}
        {proposal && <Proposed proposal={proposal} changes={verdict?.changes ?? null} incident={incident} />}
        {verdict && <Verified verdict={verdict.body} />}
      </div>
    );
  });
}
