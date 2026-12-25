import Link from "next/link";
import { CaseList, caseSignatures } from "@/components/CaseList";
import { GateBars } from "@/components/GateBars";
import { Signatures } from "@/components/Signatures";
import { SymptomChart } from "@/components/SymptomChart";
import { benchmark, replays } from "@/lib/data";

export default function Home() {
  const cases = replays();
  const shown = cases.find((c) => c.packet.verdicts[0]?.body.result === "PASS" && c.packet.proposals[0]?.body.outcome === "patch") ?? cases[0]!;
  const { sets } = benchmark();
  return (
    <>
      <section>
        <h1>An AI may propose the fix. It may not sign it off.</h1>
        <p className="lede">
          Some data errors pass every test and still put wrong numbers in a report. Here an AI agent investigates them, a separate verifier with no AI
          has to prove the repair, and a person decides.
        </p>
        <div className="row" style={{ marginTop: 28 }}>
          <Link className="button" href={`/cases/${shown.id}`}>Decide a case yourself</Link>
          <Link className="button plain" href="/benchmark">See how often it is wrong</Link>
        </div>
      </section>

      <section className="stack" style={{ gap: 28 }}>
        <SymptomChart changes={shown.answer.changes} symptom={shown.incident.symptom} show={["before", "after"]} />
        <Signatures items={caseSignatures(shown)} />
      </section>

      <section>
        <h2>How many wrong repairs get through?</h2>
        <p className="lede">
          The same wrong repairs went through three gates, for kinds of fault that nobody had tuned anything for.
        </p>
        <div style={{ marginTop: 32 }}><GateBars set={sets.unseen} group="wrong" /></div>
        <div className="prose" style={{ marginTop: 32 }}>
          <p>
            Being safe is not the same as being useful. On those new faults the verifier also refused all 13 repairs that were right. It trusts what
            the hospital sends, and here the hospital was the one in error. <Link href="/benchmark">The benchmark page has both sides.</Link>
          </p>
        </div>
      </section>

      <section>
        <h2>Recorded cases</h2>
        <p className="lede">Real runs of a free model on a laptop, including the ones it got wrong. The third line is yours to sign.</p>
        <div style={{ marginTop: 28 }}><CaseList cases={cases} /></div>
      </section>
    </>
  );
}
