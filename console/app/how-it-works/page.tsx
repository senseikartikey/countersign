import type { Metadata } from "next";
import Link from "next/link";
import { CHECKS } from "@/lib/words";

export const metadata: Metadata = { title: "How it works" };

const RULES = [
  ["Whoever proposes never approves", "The agent, the verifier and the person are separate. The database itself refuses an approval from the one who proposed."],
  ["What was proven is what gets merged", "An approval belongs to one exact patch on one exact version of the data. If either has moved, the approval is void and the proof starts again."],
  ["The verifier never sees the answer", "It works with what a real system would have. Only the benchmark’s grader knows the truth, and it scores the agent and the verifier alike."],
  ["“I don’t know” counts as an answer", "Some data is lost for good. Saying so is right, and guessing is wrong."],
] as const;

const PATH = [
  ["Data comes in", "Three simulated hospitals send emergency department events. A dbt pipeline turns them into a daily report. The tables live in Apache Iceberg, with Nessie giving the data branches the way git does for code."],
  ["Something looks odd", "A detector compares the report with its own history and with the counts each hospital sends. It reports the symptom and never guesses at the cause."],
  ["The agent investigates", "A language model on a laptop works through eleven tools: it can query, read code and history, edit a copy and test its patch. It holds no password that could change the real pipeline."],
  ["The verifier rebuilds", "It ignores everything the agent built, applies the patch to a clean copy inside a container with no network, and runs its checks. If it refuses, the agent gets one more try and is told only which checks failed."],
  ["A person decides", "They see the patch, the numbers before and after, and every check. Nothing merges without them."],
  ["The merge is checked", "Code and data live in two systems that share no transaction. If any step fails, both go back to where they were. This was tested by killing the services before and after every merge step."],
] as const;

const STACK = [
  ["Control plane", "Java 25, Spring Boot, Temporal, Postgres"],
  ["Agent and tools", "Python, Model Context Protocol, open models through Ollama"],
  ["Pipeline and data", "dbt, DuckDB, Apache Iceberg, Nessie, SeaweedFS"],
  ["Site and console", "Next.js, TypeScript"],
] as const;

export default function How() {
  return (
    <>
      <h1 className="page">How it works</h1>
      <p className="lede">
        A pipeline can be green and the numbers still wrong. Countersign finds that kind of error, lets an AI agent look for the cause, and makes sure the
        agent&rsquo;s word is never enough.
      </p>
      <section>
        <h2>From odd number to merged repair</h2>
        <ol className="prose stack" style={{ gap: 26, marginTop: 26 }}>
          {PATH.map(([title, text]) => <li key={title} style={{ paddingLeft: 0 }} className="plain"><h3>{title}</h3><p className="muted">{text}</p></li>)}
        </ol>
      </section>
      <section>
        <h2>Four rules</h2>
        <div className="facts" style={{ marginTop: 26 }}>
          {RULES.map(([title, text]) => <div key={title}><h3>{title}</h3><p className="muted">{text}</p></div>)}
        </div>
      </section>
      <section>
        <h2>What the verifier checks</h2>
        <p className="lede">No AI, and the same answer every time. A patch goes through the first ten. The last one tests a claim that the data cannot be repaired, or that nothing is wrong.</p>
        <div className="scroll" style={{ marginTop: 20 }}>
          <table><tbody>{Object.entries(CHECKS).map(([k, c]) => <tr key={k}><th scope="row" style={{ whiteSpace: "nowrap", color: "var(--ink)" }}>{c.name}</th><td>{c.asks}</td></tr>)}</tbody></table>
        </div>
        <p className="prose" style={{ marginTop: 20 }}><Link href="/benchmark">See what each repair ran into</Link></p>
      </section>
      <section>
        <h2>Built with</h2>
        <div className="scroll"><table><tbody>{STACK.map(([k, v]) => <tr key={k}><th scope="row" style={{ whiteSpace: "nowrap", color: "var(--ink)" }}>{k}</th><td>{v}</td></tr>)}</tbody></table></div>
        <p className="prose muted" style={{ marginTop: 20 }}>This site shows recordings. The full system runs on one machine, because running it for the public would cost money and prove nothing more.</p>
      </section>
    </>
  );
}
