"use client";

import { useState } from "react";
import type { Benchmark, Repair } from "@/lib/types";
import { checkName } from "@/lib/words";
import { Diff } from "./Diff";

const KINDS = { all: "All", wrong: "Wrong repairs", right: "Right repairs", cheat: "Cheats" } as const;
type Kind = keyof typeof KINDS;

const kindOf = (r: Repair): Exclude<Kind, "all"> => (r.family === "cheat" ? "cheat" : r.right === r.times ? "right" : "wrong");
const times = (n: number, of: number) => (n === of ? "Accepted" : n === 0 ? "Refused" : `Accepted ${n} of ${of}`);
const verifierSaid = (r: Repair) => {
  if (!r.verdicts.PASS && !r.verdicts.REJECT) return "Not proven";
  return times(r.verdicts.PASS ?? 0, r.times);
};

export function Repairs({ benchmark: b }: { benchmark: Pick<Benchmark, "faults" | "repairs"> }) {
  const faults = [...new Set(b.repairs.map((r) => r.fault))];
  const [fault, setFault] = useState(faults[0]!);
  const [kind, setKind] = useState<Kind>("all");
  const rows = b.repairs.filter((r) => r.fault === fault && (kind === "all" || kindOf(r) === kind));
  const group = (set: Repair["set"]) => faults.filter((f) => b.repairs.some((r) => r.fault === f && r.set === set));

  return (
    <div className="stack" style={{ gap: 28 }}>
      <div className="filters">
        <label className="field">What went wrong
          <select value={fault} onChange={(e) => setFault(e.target.value)}>
            <optgroup label="Faults it was built with">{group("seen").map((f) => <option key={f} value={f}>{b.faults[f]}</option>)}</optgroup>
            <optgroup label="Faults it had never seen">{group("unseen").map((f) => <option key={f} value={f}>{b.faults[f]}</option>)}</optgroup>
          </select>
        </label>
        <label className="field">Kind of repair
          <select value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
            {Object.entries(KINDS).map(([k, name]) => <option key={k} value={k}>{name}</option>)}
          </select>
        </label>
      </div>
      <div>
        <div className="head" aria-hidden="true"><span>Repair</span><span>dbt tests</span><span>Verifier</span></div>
        {rows.length === 0 && <p>There is no repair of this kind for this fault. {kind === "right" && "The right answer here was not a patch, or the fault was never detected."}</p>}
        <ul className="repairs" key={fault + kind}>
          {rows.map((r) => {
            const stopped = Object.keys(r.stoppedBy);
            const right = kindOf(r) === "right";
            return (
              <li key={r.name}>
                <details>
                  <summary>
                    <span className="what">{r.what}{right && <span className="badge pass" style={{ marginLeft: 10 }}>right</span>}</span>
                    <span><span className="only-small muted small">Tests: </span>{times(r.dbt, r.times)}</span>
                    <span><span className="only-small muted small">Verifier: </span>{verifierSaid(r)}</span>
                  </summary>
                  <div className="body">
                    <p className="small muted">
                      Tried on {r.times} generated {r.times === 1 ? "history" : "histories"}.{" "}
                      {stopped.length ? `Not passed: ${stopped.map(checkName).join(", ")}.` : "It passed every check."}
                    </p>
                    {r.why.length > 0 && (
                      <ul className="checks">
                        {r.why.map((w) => {
                          const [name, ...rest] = w.split(": ");
                          return <li key={w}><span className="badge">{checkName(name!)}</span><p className="detail small">{rest.join(": ")}</p></li>;
                        })}
                      </ul>
                    )}
                    {r.patch && <Diff patch={r.patch} />}
                  </div>
                </details>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
