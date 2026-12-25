import type { GateName, GateSet, Group } from "@/lib/types";
import { share } from "@/lib/words";

const GATES: [GateName, string][] = [["trust", "Trust the agent"], ["dbt", "Run the dbt tests"], ["verifier", "Ask the verifier"]];
const pct = (v: number) => `${(v * 100).toFixed(v > 0 && v < 0.02 ? 1 : 0)}%`;

/** One group of repairs, through each of the three gates. The thin line is the 95% interval. */
export function GateBars({ set, group, good = false }: { set: GateSet; group: Group; good?: boolean }) {
  return (
    <div className="gates"><div className="bars">
      {GATES.map(([gate, name]) => {
        const s = set.gates[gate][group];
        return (
          <div className={`bar${good ? " good" : ""}`} key={gate}>
            <span>{name}</span>
            <div className="track" aria-hidden="true">
              <div className="fill" style={{ width: `${(s.hits / s.of) * 100}%` }} />
              <div className="range" style={{ left: `${s.low * 100}%`, width: `${(s.high - s.low) * 100}%` }} />
            </div>
            <p className="figure"><b>{share(s.hits, s.of)}</b> <span>{s.hits} of {s.of}<br />95% interval {pct(s.low)} to {pct(s.high)}</span></p>
          </div>
        );
      })}
    </div></div>
  );
}
