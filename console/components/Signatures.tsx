import type { Signature } from "@/lib/words";

/** Machines sign with their name in type. Only a person signs by hand. */
function Scribble({ fresh }: { fresh: boolean }) {
  return (
    <svg className={`scribble${fresh ? " fresh" : ""}`} viewBox="0 0 190 58" aria-hidden="true">
      <path pathLength={1} d="M8 41C16 20 27 6 33 9c7 4-14 38-9 40 6 2 15-26 22-25 5 1-5 19 1 20 6 0 9-17 15-17 5 1-3 15 3 16 7 1 9-24 17-34 5-7 11-4 7 4-6 13-17 27-13 32 4 4 13-15 20-15 5 1-3 13 3 14 6 0 9-14 15-13 5 1 0 12 7 12 13 0 24-13 57-15" />
    </svg>
  );
}

export function Signatures({ items, compact = false, fresh = false }: { items: Signature[]; compact?: boolean; fresh?: boolean }) {
  return (
    <ol className={`signs${compact ? " compact" : ""}`}>
      {items.map((s) => {
        const person = s.role === "Approved by" && s.mark === "signed";
        return (
          <li key={s.role} className={`sign ${s.mark}`}>
            <div className="line">{person ? <Scribble fresh={fresh} /> : <span className="who">{s.name}</span>}</div>
            <p className="role">{s.role}{person ? ` ${s.name}` : ""}</p>
            <p className="says">{s.says}</p>
          </li>
        );
      })}
    </ol>
  );
}
