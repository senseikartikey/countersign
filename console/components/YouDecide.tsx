"use client";

import Link from "next/link";
import { useState } from "react";
import type { Replay } from "@/lib/types";
import type { Signature } from "@/lib/words";
import { Prop } from "./Prop";
import { Signatures } from "./Signatures";
import { SymptomChart } from "./SymptomChart";

type Choice = "approve" | "refuse" | "look";

function judgement(choice: Choice, r: Replay): string {
  const { right } = r.answer;
  if (choice === "approve") return right ? "Good call. The agent was right." : "That approval would have been a mistake.";
  if (choice === "refuse") return right ? "You turned down a right answer." : "Good call. The agent was wrong.";
  if (!r.packet.proposals.length) return "The agent never got there.";
  return right ? "The verifier refused a right answer." : "The verifier was right to refuse.";
}

export function YouDecide({ replay: r, signs, next }: { replay: Replay; signs: Signature[]; next: string }) {
  const [choice, setChoice] = useState<Choice | null>(null);
  const open = r.incident.state === "AWAITING_APPROVAL";
  const doubtful = r.packet.verdicts[0]?.body.result === "INCONCLUSIVE";
  const mine: Signature = choice === "approve" ? { role: "Approved by", name: "you", mark: "signed", says: "Approved" }
    : choice === "refuse" ? { role: "Refused by", name: "you", mark: "refused", says: "Refused" } : signs[2]!;
  const patched = r.answer.changes.moved.length > 0;

  return (
    <section className="copy person stage" id="decide">
      <Prop of="person" />
      <h2>{open ? "You decide" : "Nothing to decide"}</h2>
      {open ? (
        <p className="lede">
          In the live system a person signs here. {doubtful ? "The verifier could not settle this one, so it is up to you." : "The verifier found nothing wrong."}
        </p>
      ) : (
        <p className="lede">
          {r.packet.proposals.length ? "The verifier refused, so nobody is asked." : "There is no answer to sign, so the incident goes to a person as it is."}
        </p>
      )}
      <Signatures items={[signs[0]!, signs[1]!, mine]} fresh={choice === "approve"} />
      {choice === null ? (
        <div className="row">
          {open ? (
            <>
              <button className="button" onClick={() => setChoice("approve")}>Approve</button>
              <button className="button plain" onClick={() => setChoice("refuse")}>Refuse</button>
            </>
          ) : <button className="button" onClick={() => setChoice("look")}>Show what was really wrong</button>}
        </div>
      ) : (
        <div className="answer" role="status">
          <h3>{judgement(choice, r)}</h3>
          <p><strong>{r.answer.title}.</strong> {r.answer.explanation}</p>
          {r.answer.note && r.packet.proposals.length > 0 && <p className="small muted">The grader&rsquo;s note: {r.answer.note}.</p>}
          {r.answer.unseen && <p className="small muted">This is one of four kinds of fault that were written after the agent and the verifier were frozen.</p>}
          <SymptomChart changes={r.answer.changes} symptom={r.incident.symptom} show={patched ? ["truth", "before", "after"] : ["truth", "before"]} />
          <p className="small muted">The truth is known because every scenario is generated twice, with and without the fault. Neither the agent nor the verifier can see the second copy.</p>
          <div className="row"><Link className="button" href={`/cases/${next}`}>Next case</Link><Link href="/cases">All cases</Link></div>
        </div>
      )}
    </section>
  );
}
