import Link from "next/link";
import { CaseList, caseSignatures } from "@/components/CaseList";
import { Form } from "@/components/Form";
import { Through } from "@/components/Through";
import { Walk, type Stop } from "@/components/Walk";
import { agents, benchmark, diagram, featured, quoted, replays } from "@/lib/data";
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

  const stops: Stop[] = [
    {
      who: "machine", title: "The report looks wrong. Every test is green.", nodes: ["detector", "control"], edges: ["open"],
      body: (
        <>
          <p>A detector compares the daily report with the counts each hospital sends. For {day(DAY, true)} they disagree, and nothing in the pipeline has failed.</p>
          <div className="copy slip"><dl className="filled"><div><dt>Report</dt><dd>{said} arrivals</dd></div><div><dt>Hospital</dt><dd>{now} arrivals</dd></div><div><dt>dbt tests</dt><dd>all pass</dd></div></dl></div>
        </>
      ),
    },
    {
      who: "agent", title: "An AI agent looks for the cause", nodes: ["control", "agent"], edges: ["ask"],
      body: (
        <>
          <p>It can query the data and read the code and its history. It has no password that could change either one. Here it found the cause at step {quoted(shown, QUOTE)} of {steps}:</p>
          <blockquote className="copy slip agent mono">{QUOTE}</blockquote>
        </>
      ),
    },
    {
      who: "agent", title: "It tries a repair on a copy", nodes: ["agent", "sandbox"], edges: ["try"],
      body: (
        <>
          <p>A second Medicaid record had arrived without closing the first, so {twice} visits that day were counted twice. The patch builds and the tests pass.</p>
          <div className="copy slip agent"><dl className="filled"><div><dt>Build</dt><dd>succeeded</dd></div><div><dt>dbt tests</dt><dd>all pass</dd></div><div><dt>Proven</dt><dd>nothing yet</dd></div></dl></div>
          <p>The tests were green before the repair too. They cannot tell a right number from a wrong one.</p>
        </>
      ),
    },
    {
      who: "verifier", title: "A verifier with no AI starts from zero", nodes: ["control", "verifier", "sandbox"], edges: ["prove", "build"],
      body: (
        <>
          <p>It takes the patch, ignores everything else the agent built, and rebuilds the report on a clean copy. Then it runs its checks.</p>
          <ul className="copy slip verifier ticks">{verdict.checks.map((c) => <li key={c.name} className={c.status}>{checkName(c.name)}</li>)}</ul>
        </>
      ),
    },
    {
      who: "machine", title: "The proof is tied to this exact patch", nodes: ["control", "records"], edges: ["store"],
      body: (
        <>
          <p>If the code, the data or the patch changes at all, the proof no longer counts and the work starts again.</p>
          <div className="copy slip"><dl className="filled"><div><dt>Patch</dt><dd>{verdict.patch_sha256.slice(0, 16)}</dd></div><div><dt>Data</dt><dd>{verdict.data_sha256.slice(0, 16)}</dd></div><div><dt>Code</dt><dd>{proposal.base_commit.slice(0, 16)}</dd></div></dl></div>
        </>
      ),
    },
    {
      who: "person", title: "A person decides", nodes: ["person", "control"], edges: ["decide"],
      body: (
        <>
          <p>They see the patch, the numbers before and after, and every check. The database itself refuses an approval from whoever proposed the repair.</p>
          <div className="copy slip person"><p>In this recording, that is you.</p><Link className="button" href={`/cases/${shown.id}`}>Open the case</Link></div>
        </>
      ),
    },
    {
      who: "machine", title: "Code and data move together", nodes: ["control", "main"], edges: ["merge"],
      body: (
        <>
          <p>In the live system an approval merges both, then compares the result with what was proven. If anything differs, both go back. Services were killed around every merge step to test this: each run ended with one full merge or none.</p>
          <p><Link href="/how-it-works">See how it works</Link></p>
        </>
      ),
    },
  ];

  return (
    <>
      <div className="blue">
        <section className="wrap hero">
          <div>
            <h1><span>An AI may propose the fix. </span><span>It may not sign it off.</span></h1>
            <p className="lede">
              Some data errors pass every test and still put wrong numbers in a hospital report. An AI agent looks for the cause, a verifier with no AI has
              to prove the repair, and a person signs.
            </p>
            <div className="row"><a className="button" href="#follow">Follow one error</a><Link className="button plain" href="/benchmark">See how often it is wrong</Link></div>
          </div>
          <Form
            case={shown.id} place={hospital(symptom.facility_code)} day={day(DAY, true)} said={said} true={now}
            signs={caseSignatures(shown)} right={shown.answer.right} wrongOnes={cases.filter((c) => !c.answer.right).length} cases={cases.length}
          />
        </section>
        <section className="wrap" id="follow">
          <h2>Follow one error through the system</h2>
          <Walk map={diagram("system")} stops={stops} label="Map of the system. The control plane talks to the detector, the agent, the verifier, the records, the person and the main branch. The agent has no line to the main branch." />
        </section>
      </div>

      <div className="wrap">
        <section>
          <h2>How many wrong repairs get through?</h2>
          <p className="lede">
            The same repairs went through three gates, for kinds of fault that nobody had tuned anything for. Each square is one repair. Filled ones got through.
          </p>
          <Through set={sets.unseen} />
          <p className="prose">
            Safe is not the same as useful. On those new faults the verifier also refused all 13 patches that were right; the four answers it let through only asked a person for help. It trusts what
            the hospital sends, and here the hospital was the one in error. <Link href="/benchmark">The benchmark has both sides.</Link>
          </p>
          <p className="prose">
            Those repairs came from a library. A real model, in {runs.all} scored runs, was right {runs.right} times and sent {wrong} wrong answers. The verifier
            called {runs.proven === 0 ? "none" : runs.proven} of them proven: it refused {runs.refused} and passed {runs.warned} to a person, marked as not proven.
          </p>
        </section>

        <section>
          <h2>Now you sign</h2>
          <p className="lede">Real runs of a free model on a laptop, including the ones it got wrong. Read the work, then decide.</p>
          <CaseList cases={cases} />
        </section>
      </div>
    </>
  );
}
