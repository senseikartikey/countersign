"use client";

import Link from "next/link";
import { useState } from "react";
import type { Signature } from "@/lib/words";
import { Prop } from "./Prop";
import { Signatures } from "./Signatures";

type Props = { case: string; day: string; place: string; said: string; true: string; signs: Signature[]; right: boolean; wrongOnes: number; cases: number };

/** The last thing on the home page: the agent and the verifier have signed, and the visitor has not. */
export function Form(p: Props) {
  const [choice, setChoice] = useState<"approve" | "refuse" | null>(null);
  const [agent, verifier] = p.signs;
  const you: Signature = choice === "approve" ? { role: "Approved by", name: "you", mark: "signed", says: "Approved" }
    : choice === "refuse" ? { role: "Refused by", name: "you", mark: "refused", says: "Refused" }
    : { role: "Your signature", name: "", mark: "waiting", says: "Nothing merges without it" };
  return (
    <section className="closing form" id="sign">
      <div className="panel lime">
        <h2>One signature is missing. It is yours.</h2>
        <p className="lede">{p.place}, {p.day}. The report said {p.said} arrivals. With the repair it says {p.true}.</p>
        <Signatures items={[agent!, verifier!, you]} fresh={choice === "approve"} />
        {choice === null ? (
          <div className="row">
            <button className="button" onClick={() => setChoice("approve")}>Approve</button>
            <button className="button plain" onClick={() => setChoice("refuse")}>Refuse</button>
          </div>
        ) : (
          <p role="status">
            {(choice === "approve") === p.right ? "Right, but you signed without reading. " : "The repair was right, and you turned it down without reading it. "}
            The agent got only {p.cases - p.wrongOnes} of these {p.cases} cases right. <Link href={`/cases/${p.case}`}>Read this one</Link>
          </p>
        )}
      </div>
      <div className="closing-art"><Prop of="person" /></div>
    </section>
  );
}
