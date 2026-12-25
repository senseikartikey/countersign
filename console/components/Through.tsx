import type { GateName, GateSet, Group } from "@/lib/types";
import { share } from "@/lib/words";

const GATES: [GateName, string][] = [["trust", "Trust the agent"], ["dbt", "Run the dbt tests"], ["verifier", "Ask the verifier"]];

function Field({ hits, of, across }: { hits: number; of: number; across: number }) {
  const rows = Math.ceil(of / across);
  return (
    <svg className="squares" viewBox={`0 0 ${across * 10 - 2} ${rows * 10 - 2}`} aria-hidden="true">
      {Array.from({ length: of }, (_, i) => (
        <rect key={i} className={i < hits ? "through" : "held"} x={(i % across) * 10 + 0.5} y={Math.floor(i / across) * 10 + 0.5} width={7} height={7} rx={1} />
      ))}
    </svg>
  );
}

/** One square is one repair. Filled means that the gate let it through. */
export function Through({ set }: { set: GateSet }) {
  const cell = (gate: GateName, group: Group) => {
    const s = set.gates[gate][group];
    return (
      <div className={`through-cell ${group}`}>
        <p className="big">{share(s.hits, s.of)}</p>
        <p>{group === "wrong" ? "of wrong repairs get through" : "of right answers get through"}<span className="muted small">{s.hits} of {s.of}</span></p>
        <Field hits={s.hits} of={s.of} across={23} />
      </div>
    );
  };
  return (
    <div className="through-grid">
      {GATES.map(([gate, name]) => <div key={gate} className="through-gate"><h3>{name}</h3>{cell(gate, "wrong")}{cell(gate, "right")}</div>)}
    </div>
  );
}
