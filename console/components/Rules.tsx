import type { Station } from "@/lib/types";
import { Prop } from "./Prop";

const RULES: [string, string, Station][] = [
  ["Whoever proposes never approves", "The agent, the verifier and the person are separate. The database itself refuses an approval from the one who proposed.", "agent"],
  ["The verifier never sees the answer", "It works with what a real system would have. Only the benchmark’s grader knows the truth, and it scores the agent and the verifier alike.", "verifier"],
  ["What was proven is what gets merged", "An approval belongs to one exact patch on one exact version of the data. If either has moved, the approval is void and the proof starts again.", "records"],
  ["“I don’t know” counts as an answer", "Some data is lost for good. Saying so is right, and guessing is wrong.", "main"],
];

export function Rules() {
  return (
    <div className="panel lime cells">
      {RULES.map(([title, text, prop]) => (
        <div key={title} className="cell"><div><h3>{title}</h3><p>{text}</p></div><Prop of={prop} /></div>
      ))}
    </div>
  );
}
