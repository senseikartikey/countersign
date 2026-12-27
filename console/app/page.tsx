import Link from "next/link";
import { CaseList, caseSignatures } from "@/components/CaseList";
import { Diagram } from "@/components/Diagram";
import { Form } from "@/components/Form";
import { Rules } from "@/components/Rules";
import { Section } from "@/components/Section";
import { Story, type Stop } from "@/components/Story";
import { Through } from "@/components/Through";
import { agents, benchmark, featured, quoted, replays, spots } from "@/lib/data";
import { checkName, day, hospital, value } from "@/lib/words";

const QUOTE = "Exactly 48 duplicates. So the bug is overlapping payer validity for MCD starting 2026-04-27.";
/** The day the agent looked at in that step. */
const DAY = "2026-04-29";

export default function Home() {
  const cases = replays();
  const shown = featured();
  const { sets } = benchmark();
  const { symptom } = shown.incident;
  const proposal = shown.packet.proposals[0]!.body;
  const verdict = shown.packet.verdicts[0]!.body;
  const steps = shown.transcripts["1"]!.steps.length;
  const first = shown.answer.changes.series.find((p) => p.day === DAY)!;
  const said = value(first.before, symptom.metric);
  const now = value(first.after, symptom.metric);
  const twice = first.before! - first.after!;
  const runs = agents().reduce((a, r) => ({ all: a.all + r.runs, right: a.right + r.right, proven: a.proven + r.wrong.proven, warned: a.warned + r.wrong.warned, refused: a.refused + r.wrong.refused }), { all: 0, right: 0, proven: 0, warned: 0, refused: 0 });
  const wrong = runs.proven + runs.warned + runs.refused;

  const failed = verdict.checks.filter((c) => c.status === "fail" || c.status === "unsure").length;

  const stops: Stop[] = [
    {
      at: "detector", title: "The report looks wrong", tag: `${said}, not ${now}`,
      body: <p>For {day(DAY, true)} the daily report and the hospital&rsquo;s own count disagree. Every test in the pipeline is green.</p>,
    },
    {
      at: "agent", title: "An AI agent looks for the cause", tag: "cause found",
      body: (
        <>
          <p>It can query the data and read the code. It has no password that could change either one. At step {quoted(shown, QUOTE)} of {steps} it wrote:</p>
          <blockquote className="slip mono">{QUOTE}</blockquote>
        </>
      ),
    },
    {
      at: "sandbox", title: "It tries a repair on a copy", tag: "tests pass",
      body: <p>A second Medicaid record had arrived without closing the first, so {twice} visits that day were counted twice. The patch builds and the tests pass. They passed before the repair too, so that proves nothing.</p>,
    },
    {
      at: "verifier", title: "A verifier with no AI starts from zero", tag: failed ? `${failed} open` : "every check held",
      body: (
        <>
          <p>It ignores the agent&rsquo;s build, rebuilds the report on a clean copy, and runs its checks.</p>
          <ul className="ticks">{verdict.checks.map((c) => <li key={c.name} className={c.status}>{checkName(c.name)}</li>)}</ul>
        </>
      ),
    },
    {
      at: "records", title: "The proof is tied to this patch", tag: "on record",
      body: (
        <>
          <p>If the code, the data or the patch changes at all, the proof is void and the work starts again.</p>
          <dl className="filled"><div><dt>Patch</dt><dd>{verdict.patch_sha256.slice(0, 16)}</dd></div><div><dt>Data</dt><dd>{verdict.data_sha256.slice(0, 16)}</dd></div><div><dt>Code</dt><dd>{proposal.base_commit.slice(0, 16)}</dd></div></dl>
        </>
      ),
    },
    {
      at: "person", title: "A person decides", tag: "your signature",
      body: (
        <>
          <p>They see the patch, the numbers before and after, and every check. The database itself refuses an approval from whoever proposed the repair. In this recording the person is you.</p>
          <p><Link href={`/cases/${shown.id}`}>Open the case</Link></p>
        </>
      ),
    },
    {
      at: "main", title: "Code and data move together", tag: "both or neither",
      body: <p>In the live system an approval merges both, then compares the result with what was proven. If anything differs, both go back. Services were killed around every merge step: each run ended with one full merge or none.</p>,
    },
  ];

  return (
    <>
      <Story
        title="One error, start to finish" stops={stops} spots={spots()} wrong={said} right={now}
        hero={
          <>
            <h1>An AI may propose the fix. It may not sign it off.</h1>
            <p className="lede">
              Some data errors pass every test and still put wrong numbers in a hospital report. An AI agent looks for the cause, a verifier with no AI has
              to prove the repair, and a person signs.
            </p>
            <div className="row"><a className="button" href="#follow">Follow one error</a><Link className="button plain" href="/benchmark">See how often it is wrong</Link></div>
          </>
        }
      />

      <Section title="How many wrong repairs get through?" lede="The same repairs went through three gates, for kinds of fault that nobody had tuned anything for. Each square is one repair. Filled ones got through.">
        <div className="panel"><Through set={sets.unseen} /></div>
        <div className="panel mint halves">
          <div>
            <h3>Safe is not the same as useful</h3>
            <p>
              On those new faults the verifier also refused all 13 patches that were right. The four answers it let through only asked a person for help. It trusts what
              the hospital sends, and here the hospital was the one in error. <Link href="/benchmark">The benchmark has both sides.</Link>
            </p>
          </div>
          <div>
            <h3>What a real model did</h3>
            <p>
              Those repairs came from a library. A real model, in {runs.all} scored runs, was right {runs.right} times and sent {wrong} wrong answers. The verifier
              called {runs.proven === 0 ? "none" : runs.proven} of them proven: it refused {runs.refused} and passed {runs.warned} to a person, marked as not proven.
            </p>
          </div>
        </div>
      </Section>

      <Section title="Four rules nobody can skip"><Rules /></Section>

      <Section title="The same room, as a diagram" lede="The agent has no line to the main branch. Only the control plane merges, and only after a proof and a signature." aside={<Link className="button plain" href="/how-it-works">How it works</Link>}>
        <Diagram name="system" label="The control plane receives symptoms from the detector and decisions from a person. It asks the agent to investigate and the verifier to prove a patch, writes records to Postgres, and merges code and data into main. The agent and the verifier both build in a dbt sandbox with no network.">
          The agent and the verifier use the same kind of sandbox, but never each other&rsquo;s work.
        </Diagram>
      </Section>

      <Section title="Eleven recorded cases" lede="Real runs of a free model on a laptop, including the ones it got wrong. Read the work, then decide.">
        <CaseList cases={cases} />
      </Section>

      <Form
        case={shown.id} place={hospital(symptom.facility_code)} day={day(DAY, true)} said={said} true={now}
        signs={caseSignatures(shown)} right={shown.answer.right} wrongOnes={cases.filter((c) => !c.answer.right).length} cases={cases.length}
      />
    </>
  );
}
