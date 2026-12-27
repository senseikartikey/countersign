import Link from "next/link";
import type { Replay } from "@/lib/types";
import { days, headline, signatures } from "@/lib/words";
import { Signatures } from "./Signatures";

/** The third line stays open: in a recorded case the reader is the one who signs. */
export const caseSignatures = (r: Replay) => {
  const [agent, verifier, person] = signatures(r.incident.state, r.packet);
  return [agent!, verifier!, r.incident.state === "AWAITING_APPROVAL" ? { ...person!, says: "Waiting for you" } : person!];
};

export function CaseList({ cases }: { cases: Replay[] }) {
  return (
    <ul className="cases signed">
      {cases.map((r) => (
        <li key={r.id}>
          <Link href={`/cases/${r.id}`}>
            <div className="case-name">
              <h3>{headline(r.incident.symptom)}</h3>
              <p className="small muted">{days(r.incident.symptom)}</p>
            </div>
            <Signatures items={caseSignatures(r)} compact />
          </Link>
        </li>
      ))}
    </ul>
  );
}
