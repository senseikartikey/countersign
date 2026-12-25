"use client";

import { useState } from "react";
import type { Call, Transcript } from "@/lib/types";

const TOOLS: Record<string, string> = {
  list_tables: "Listed the tables", describe_table: "Looked at a table", run_sql: "Ran a query", compare_periods: "Compared periods",
  list_files: "Listed the files", read_file: "Read a file", code_history: "Read the history", edit_file: "Edited a file",
  undo_edits: "Undid its edits", test_patch: "Tested its patch", submit: "Submitted",
};
const FIRST = 6;

const main = (c: Call) => String(c.arguments.sql ?? c.arguments.path ?? c.arguments.table ?? c.arguments.outcome ?? "").replace(/\s+/g, " ");

function Arguments({ call }: { call: Call }) {
  const entries = Object.entries(call.arguments).filter(([, v]) => v !== "" && v !== null);
  if (!entries.length) return null;
  return <pre tabIndex={0}>{entries.map(([k, v]) => `${k}: ${typeof v === "string" ? v : JSON.stringify(v)}`).join("\n")}</pre>;
}

/** Everything here was written by a language model or came out of the data, so it is only ever shown as text. */
export function AgentSteps({ transcript }: { transcript: Transcript }) {
  const [all, setAll] = useState(false);
  const steps = all ? transcript.steps : transcript.steps.slice(0, FIRST);
  return (
    <div>
      <ol className="steps">
        {steps.map((s, i) => {
          const call = s.calls[0];
          const what = s.calls.length > 1 ? `Used ${s.calls.length} tools` : call ? (TOOLS[call.tool] ?? `Called ${call.tool}`) : "Wrote, but used no tool";
          return (
            <li key={i}>
              <details className={`step${s.calls.some((c) => c.result.startsWith("ERROR")) ? " bad" : ""}`}>
                <summary><span className="n">{i + 1}</span><span className="what">{what}</span><span className="arg">{call && main(call)}</span></summary>
                <div className="body">
                  {(s.thinking || s.text) && <p className="thought small">{[s.thinking, s.text].filter(Boolean).join("\n\n")}</p>}
                  {s.calls.map((c, n) => (
                    <div key={n} className="stack" style={{ gap: 8 }}>
                      <Arguments call={c} />
                      <p className="small muted">It got back:</p>
                      <pre tabIndex={0}>{c.result}</pre>
                    </div>
                  ))}
                </div>
              </details>
            </li>
          );
        })}
      </ol>
      {transcript.steps.length > FIRST && (
        <button className="text-button" onClick={() => setAll(!all)} aria-expanded={all}>
          {all ? "Show fewer steps" : `Show all ${transcript.steps.length} steps`}
        </button>
      )}
    </div>
  );
}
