"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useLive } from "@/lib/live";
import type { Details, Outcome, Transcript, Verdict } from "@/lib/types";
import { FINAL, STATES, headline, signatures } from "@/lib/words";
import { Head } from "../Head";
import { Prop } from "../Prop";
import { Signatures } from "../Signatures";
import { Attempts } from "../Stages";

type Props = { id: string; person: { name: string; canDecide: boolean } };

/** Each finished attempt leaves one transcript. It never changes, so it is fetched once. */
function useTranscripts(id: string, attempts: number): Record<string, Transcript> {
  const [found, setFound] = useState<Record<string, Transcript>>({});
  useEffect(() => {
    for (let n = 1; n <= attempts; n++) {
      fetch(`/console/api/incidents/${id}/transcripts/${n}`)
        .then((r) => (r.ok ? (r.json() as Promise<Transcript>) : null))
        .then((t) => t && setFound((old) => ({ ...old, [n]: t })))
        .catch(() => undefined);
    }
  }, [id, attempts]);
  return found;
}

export function LiveIncident({ id, person }: Props) {
  const { data, problem, refresh } = useLive<Details>(`/console/api/incidents/${id}`);
  const state = data?.incident.state;
  const tries = data?.packet.proposals.length ?? 0;
  // An attempt that ran out of budget leaves a transcript but no proposal.
  const transcripts = useTranscripts(id, state === "ESCALATED" || state === "FAILED" ? Math.min(tries + 1, 2) : tries);
  if (!data) return <p className={`pad sec ${problem ? "error" : "muted"}`} role="status">{problem || "Loading"}</p>;
  const { incident, packet, awaiting } = data;
  const verdict = packet.verdicts.at(-1);

  return (
    <>
      <Head title={headline(incident.symptom)}><p>{incident.symptom.summary}</p><p className="small"><Link href="/console">All incidents</Link></p></Head>
      <div className="sheets">
      {problem && <p className="error" role="status">{problem}</p>}
      <section className="copy stage">
        <p className="lede" role="status">
          {STATES[incident.state]}{incident.detail && FINAL.includes(incident.state) ? `: ${incident.detail}` : ""}
        </p>
        <Signatures items={signatures(incident.state, packet)} />
      </section>
      <Attempts incident={incident} packet={packet} transcripts={transcripts} />
      {state === "AWAITING_APPROVAL" && awaiting && verdict?.binding === awaiting && (
        <Decide key={awaiting} id={id} binding={awaiting} result={verdict.body.result} outcome={packet.proposals.at(-1)!.body.outcome} person={person} done={refresh} />
      )}
      <section className="copy stage">
        <h2>Record</h2>
        <ol className="timeline">
          {packet.timeline.map((e) => (
            <li key={`${e.seq}${e.action}`}>
              <time dateTime={e.at}>{e.at.slice(11, 19)}</time>
              <span>{e.actor}: {(STATES as Record<string, string>)[e.action] ?? e.action.toLowerCase()}{e.detail && <span className="muted"> ({e.detail})</span>}</span>
            </li>
          ))}
        </ol>
      </section>
      </div>
    </>
  );
}

const APPROVING: Record<Outcome, string> = {
  patch: "Approving merges exactly this patch and exactly these numbers.",
  escalate: "Approving agrees that this cannot be repaired here. Nothing is merged.",
  no_fault: "Approving agrees that the numbers are right, and closes the incident. Nothing is merged.",
};

function Decide({ id, binding, result, outcome, person, done }: { id: string; binding: string; result: Verdict["result"]; outcome: Outcome; person: Props["person"]; done: () => Promise<void> }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState("");

  const send = async (approved: boolean) => {
    setBusy(true);
    setProblem("");
    try {
      // The binding names the exact verdict on screen. If anything has moved since, the control plane refuses.
      const answer = await fetch(`/console/api/incidents/${id}/decision`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ binding, approved, note }),
      });
      if (answer.status === 409) setProblem("This changed while you were reading. Look at the new version before you decide.");
      else if (!answer.ok) setProblem("Your decision was not saved. Try again.");
      await done();
    } catch {
      setProblem("The control plane does not answer, so your decision may not have been saved. Trying again is safe.");
    }
    setBusy(false);
  };

  return (
    <section className="copy person stage">
      <Prop of="person" />
      <h2>Your decision</h2>
      <p className="lede">{result === "INCONCLUSIVE" && "The verifier could not settle this, so check it yourself first. "}{APPROVING[outcome]}</p>
      {person.canDecide ? (
        <>
          <label className="field" style={{ maxWidth: 560 }}>Note (optional)<textarea rows={2} value={note} onChange={(e) => setNote(e.target.value)} maxLength={500} /></label>
          {problem && <p className="error" role="alert">{problem}</p>}
          <div className="row">
            <button className="button" disabled={busy} onClick={() => send(true)}>Approve</button>
            <button className="button plain" disabled={busy} onClick={() => send(false)}>Refuse</button>
          </div>
        </>
      ) : <p className="muted">You are signed in as {person.name}, who may look but not decide.</p>}
    </section>
  );
}
