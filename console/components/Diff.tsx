import { parseDiff } from "@/lib/diff";

export function Diff({ patch }: { patch: string }) {
  return (
    <div>
      {parseDiff(patch).map((f) => (
        <div className="diff" key={f.path}>
          <header>{f.path}{f.status !== "changed" && ` (${f.status})`}</header>
          <pre tabIndex={0} aria-label={`Changes to ${f.path}`}>
            <code>{f.lines.map((l, i) => <span key={i} className={l.kind}>{l.text}</span>)}</code>
          </pre>
        </div>
      ))}
    </div>
  );
}
