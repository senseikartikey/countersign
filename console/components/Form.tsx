"use client";

import Link from "next/link";
import { useState } from "react";
import type { Signature } from "@/lib/words";
import { Signatures } from "./Signatures";

type Props = { case: string; day: string; place: string; said: string; true: string; signs: Signature[]; right: boolean; wrongOnes: number; cases: number };

/** The three-part form: the agent fills in the white copy, the verifier the yellow one, and the visitor signs the pink one. */
export function Form(p: Props) {
  const [choice, setChoice] = useState<"approve" | "refuse" | null>(null);
  const [agent, verifier] = p.signs;
  const you: Signature = choice === "approve" ? { role: "Approved by", name: "you", mark: "signed", says: "Approved" }
    : choice === "refuse" ? { role: "Refused by", name: "you", mark: "refused", says: "Refused" }
    : { role: "Your signature", name: "", mark: "waiting", says: "Nothing merges without it" };
  return (
    <div className="form">
      <div className="copy agent">
        <dl className="filled">
          <div><dt>Hospital</dt><dd>{p.place}, {p.day}</dd></div>
          <div><dt>Report said</dt><dd>{p.said} arrivals</dd></div>
          <div><dt>With the repair</dt><dd>{p.true} arrivals</dd></div>
        </dl>
        <Signatures items={[agent!]} />
      </div>
      <div className="copy verifier"><Signatures items={[verifier!]} /></div>
      <div className="copy person">
        <Signatures items={[you]} fresh={choice === "approve"} />
        {choice === null ? (
          <div className="row">
            <button className="button" onClick={() => setChoice("approve")}>Approve</button>
            <button className="button plain" onClick={() => setChoice("refuse")}>Refuse</button>
          </div>
        ) : (
          <p className="small" role="status">
            {(choice === "approve") === p.right ? "Right, but you signed without reading. " : "The repair was right, and you signed without reading it. "}
            The agent got only {p.cases - p.wrongOnes} of these {p.cases} cases right. <Link href={`/cases/${p.case}`}>Read this one</Link>
          </p>
        )}
      </div>
    </div>
  );
}
