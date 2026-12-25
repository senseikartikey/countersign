"use client";

import Link from "next/link";
import { useLive } from "@/lib/live";
import type { Incident } from "@/lib/types";
import { FINAL, STATES, days, headline } from "@/lib/words";

export function Queue() {
  const { data, problem } = useLive<Incident[]>("/console/api/incidents");
  if (!data) return <p className={problem ? "error" : "muted"} role="status">{problem || "Loading"}</p>;
  const waiting = data.filter((i) => i.state === "AWAITING_APPROVAL");
  const running = data.filter((i) => !FINAL.includes(i.state) && i.state !== "AWAITING_APPROVAL");
  const done = data.filter((i) => FINAL.includes(i.state));
  return (
    <>
      {problem && <p className="error" role="status" style={{ marginBottom: 20 }}>{problem}</p>}
      <Group title="Needs your decision" items={waiting} empty="Nothing is waiting for you." />
      <Group title="In progress" items={running} empty="Nothing is running." />
      <Group title="Finished" items={done} empty="Nothing has finished yet." />
    </>
  );
}

function Group({ title, items, empty }: { title: string; items: Incident[]; empty: string }) {
  return (
    <section style={{ marginTop: 0, marginBottom: 48 }}>
      <h2 style={{ marginBottom: 14 }}>{title}</h2>
      {items.length === 0 ? <p className="muted">{empty}</p> : (
        <ul className="cases">
          {items.map((i) => (
            <li key={i.id}>
              <Link href={`/console/${i.id}`}>
                <div><h3>{i.symptom.metric ? headline(i.symptom) : i.id}</h3>{i.symptom.metric && <p className="small muted">{days(i.symptom)}</p>}</div>
                <div><p>{STATES[i.state]}</p><p className="small muted">{i.detail}</p></div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
