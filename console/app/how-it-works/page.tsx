import type { Metadata } from "next";
import Link from "next/link";
import { Diagram } from "@/components/Diagram";
import { Head } from "@/components/Head";
import { Rules } from "@/components/Rules";
import { Section } from "@/components/Section";
import { CHECKS } from "@/lib/words";

export const metadata: Metadata = { title: "How it works" };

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
      <Head title="How it works" prop="agent">
        A pipeline can be green and the numbers still wrong. Countersign finds that kind of error, lets an AI agent look for the cause, and makes sure the
        agent&rsquo;s word is never enough.
      </Head>
        <Section title="Who may touch what" lede="The agent has no line to the main branch. Only the control plane merges, and only after a proof and a signature.">
          <Diagram name="system" label="The control plane receives symptoms from the detector and decisions from a person. It asks the agent to investigate and the verifier to prove a patch, writes records to Postgres, and merges code and data into main. The agent and the verifier both build in a dbt sandbox with no network.">
            The agent and the verifier use the same kind of sandbox, but never each other&rsquo;s work.
          </Diagram>
        </Section>

        <Section title="Four rules">
          <Rules />
        </Section>

        <Section title="The life of an incident" lede="A refused patch gets one more try, and the agent is told only which checks failed. If main moves while a person is reading, the proof starts again.">
          <Diagram name="incident" label="An incident goes from investigating to verifying, awaiting approval, merging, reconciling and closed. It can also end as escalated, rejected, expired or rolled back.">
            A person can also refuse, and an answer of &ldquo;nothing is wrong&rdquo; or &ldquo;this cannot be repaired&rdquo; closes or escalates without a merge.
          </Diagram>
        </Section>

        <Section title="Two systems, one merge" lede="Code lives in git and tables live in Nessie, and they share no transaction. So every step can be repeated, and both can be undone.">
          <Diagram name="merge" label="After an approval the control plane saves and reads back the decision, takes a lock, checks that git and Nessie have not moved, moves the code, merges the tables, asks the verifier whether the result equals what was verified, and releases the lock.">
            Services were killed before and after every merge step. All 19 tests ended with one full merge or none.
          </Diagram>
        </Section>

        <Section title="What the verifier checks" lede="No AI, and the same answer every time. A patch goes through the first ten. The last one tests a claim that the data cannot be repaired, or that nothing is wrong.">
          <div className="panel lime scroll">
            <table><tbody>{Object.entries(CHECKS).map(([k, c]) => <tr key={k}><th scope="row">{c.name}</th><td>{c.asks}</td></tr>)}</tbody></table>
          </div>
          <div className="panel mint"><p><Link href="/benchmark">See what each repair ran into</Link></p></div>
        </Section>

        <Section title="How events reach the report" lede="Three simulated hospitals send events, sometimes twice and sometimes broken. They wait on a branch of their own until a pipeline run takes them in.">
          <Diagram name="events" label="Hospitals send events to a Kafka topic. An ingest service checks them, sends malformed ones to a dead letter topic and commits good ones to a landing branch. A pipeline run holding the lock publishes them to main.">
            If events went straight to main, every batch would void the approval that a person was about to give.
          </Diagram>
        </Section>

        <Section title="One incident, measured" lede="One trace follows an incident through all four services. Most of the time goes to waiting for the decision.">
          <Diagram name="trace" label="A measured trace of 40.67 seconds: 1.12 seconds to detect, 4.83 to investigate, 5.46 to verify, 27.5 waiting for a decision, and about one second to merge and check.">
            This run used a scripted agent so that it can be repeated, and a test script gave the approval. The real model takes one to three minutes.
          </Diagram>
        </Section>

        <Section title="What is written down" lede="A decision belongs to a hash of one patch, one version of the code and one version of the data. It cannot be used for anything else.">
          <Diagram name="records" label="Database tables: an incident has proposals, a proposal has verdicts, a verdict has at most one decision, and an incident leaves audit events.">
            The application can add to the audit log. It cannot change or delete what is there.
          </Diagram>
        </Section>

        <Section title="Built with">
          <div className="panel scroll"><table><tbody>{STACK.map(([k, v]) => <tr key={k}><th scope="row">{k}</th><td>{v}</td></tr>)}</tbody></table></div>
          <div className="panel mint prose"><p>This site shows recordings. The full system runs on one machine, because running it for the public would cost money and prove nothing more.</p></div>
        </Section>
    </>
  );
}
