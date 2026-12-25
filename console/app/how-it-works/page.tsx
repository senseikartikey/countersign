import type { Metadata } from "next";
import Link from "next/link";
import { Diagram } from "@/components/Diagram";
import { Head } from "@/components/Head";
import { CHECKS } from "@/lib/words";

export const metadata: Metadata = { title: "How it works" };

const RULES = [
  ["Whoever proposes never approves", "The agent, the verifier and the person are separate. The database itself refuses an approval from the one who proposed."],
  ["What was proven is what gets merged", "An approval belongs to one exact patch on one exact version of the data. If either has moved, the approval is void and the proof starts again."],
  ["The verifier never sees the answer", "It works with what a real system would have. Only the benchmark’s grader knows the truth, and it scores the agent and the verifier alike."],
  ["“I don’t know” counts as an answer", "Some data is lost for good. Saying so is right, and guessing is wrong."],
] as const;

const STACK = [
  ["Control plane", "Java 25, Spring Boot, Temporal, Postgres"],
  ["Agent and tools", "Python, Model Context Protocol, open models through Ollama"],
  ["Pipeline and data", "Kafka, dbt, DuckDB, Apache Iceberg, Nessie, SeaweedFS"],
  ["Tracing", "OpenTelemetry, Grafana"],
  ["Site and console", "Next.js, TypeScript"],
] as const;

export default function How() {
  return (
    <>
      <Head title="How it works">
        A pipeline can be green and the numbers still wrong. Countersign finds that kind of error, lets an AI agent look for the cause, and makes sure the
        agent&rsquo;s word is never enough.
      </Head>
      <div className="wrap page-body">
        <section>
          <h2>Who may touch what</h2>
          <p className="lede">The agent has no line to the main branch. Only the control plane merges, and only after a proof and a signature.</p>
          <Diagram name="system" label="The control plane receives symptoms from the detector and decisions from a person. It asks the agent to investigate and the verifier to prove a patch, writes records to Postgres, and merges code and data into main. The agent and the verifier both build in a dbt sandbox with no network.">
            The agent and the verifier use the same kind of sandbox, but never each other&rsquo;s work.
          </Diagram>
        </section>

        <section>
          <h2>Four rules</h2>
          <div className="facts">
            {RULES.map(([title, text]) => <div key={title}><h3>{title}</h3><p className="muted">{text}</p></div>)}
          </div>
        </section>

        <section>
          <h2>The life of an incident</h2>
          <p className="lede">A refused patch gets one more try, and the agent is told only which checks failed. If main moves while a person is reading, the proof starts again.</p>
          <Diagram name="incident" label="An incident goes from investigating to verifying, awaiting approval, merging, reconciling and closed. It can also end as escalated, rejected, expired or rolled back.">
            A person can also refuse, and an answer of &ldquo;nothing is wrong&rdquo; or &ldquo;this cannot be repaired&rdquo; closes or escalates without a merge.
          </Diagram>
        </section>

        <section>
          <h2>Two systems, one merge</h2>
          <p className="lede">Code lives in git and tables live in Nessie, and they share no transaction. So every step can be repeated, and both can be undone.</p>
          <Diagram name="merge" label="After an approval the control plane saves and reads back the decision, takes a lock, checks that git and Nessie have not moved, moves the code, merges the tables, asks the verifier whether the result equals what was verified, and releases the lock.">
            Services were killed before and after every merge step. All 19 tests ended with one full merge or none.
          </Diagram>
        </section>

        <section>
          <h2>What the verifier checks</h2>
          <p className="lede">No AI, and the same answer every time. A patch goes through the first ten. The last one tests a claim that the data cannot be repaired, or that nothing is wrong.</p>
          <div className="copy verifier scroll">
            <table><tbody>{Object.entries(CHECKS).map(([k, c]) => <tr key={k}><th scope="row">{c.name}</th><td>{c.asks}</td></tr>)}</tbody></table>
          </div>
          <p><Link href="/benchmark">See what each repair ran into</Link></p>
        </section>

        <section>
          <h2>How events reach the report</h2>
          <p className="lede">Three simulated hospitals send events, sometimes twice and sometimes broken. They wait on a branch of their own until a pipeline run takes them in.</p>
          <Diagram name="events" label="Hospitals send events to a Kafka topic. An ingest service checks them, sends malformed ones to a dead letter topic and commits good ones to a landing branch. A pipeline run holding the lock publishes them to main.">
            If events went straight to main, every batch would void the approval that a person was about to give.
          </Diagram>
        </section>

        <section>
          <h2>One incident, measured</h2>
          <p className="lede">One trace follows an incident through all four services. Most of the time goes to waiting for the decision.</p>
          <Diagram name="trace" label="A measured trace of 40.67 seconds: 1.12 seconds to detect, 4.83 to investigate, 5.46 to verify, 27.5 waiting for a decision, and about one second to merge and check.">
            This run used a scripted agent so that it can be repeated, and a test script gave the approval. The real model takes one to three minutes.
          </Diagram>
        </section>

        <section>
          <h2>What is written down</h2>
          <p className="lede">A decision belongs to a hash of one patch, one version of the code and one version of the data. It cannot be used for anything else.</p>
          <Diagram name="records" label="Database tables: an incident has proposals, a proposal has verdicts, a verdict has at most one decision, and an incident leaves audit events.">
            The application can add to the audit log. It cannot change or delete what is there.
          </Diagram>
        </section>

        <section>
          <h2>Built with</h2>
          <div className="scroll"><table><tbody>{STACK.map(([k, v]) => <tr key={k}><th scope="row">{k}</th><td>{v}</td></tr>)}</tbody></table></div>
          <p className="prose muted">This site shows recordings. The full system runs on one machine, because running it for the public would cost money and prove nothing more.</p>
        </section>
      </div>
    </>
  );
}
