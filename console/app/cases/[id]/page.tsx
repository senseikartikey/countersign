import type { Metadata } from "next";
import { caseSignatures } from "@/components/CaseList";
import { Attempts } from "@/components/Stages";
import { SymptomChart } from "@/components/SymptomChart";
import { YouDecide } from "@/components/YouDecide";
import { caseIds, replay } from "@/lib/data";
import { headline } from "@/lib/words";

type Props = { params: Promise<{ id: string }> };

export const dynamicParams = false;
export const generateStaticParams = () => caseIds().map((id) => ({ id }));
export async function generateMetadata({ params }: Props): Promise<Metadata> {
  return { title: headline(replay((await params).id).incident.symptom) };
}

export default async function Case({ params }: Props) {
  const { id } = await params;
  const r = replay(id);
  const ids = caseIds();
  return (
    <>
      <h1 className="page">{headline(r.incident.symptom)}</h1>
      <p className="lede">Every test in the pipeline passes, but the detector raised this alert:</p>
      <blockquote className="quote" style={{ margin: "18px 0 0" }}>{r.incident.symptom.summary}</blockquote>
      <section style={{ marginTop: 40 }}>
        <SymptomChart changes={r.answer.changes} symptom={r.incident.symptom} show={["before"]} />
      </section>
      <Attempts incident={r.incident} packet={r.packet} transcripts={r.transcripts} />
      <YouDecide replay={r} signs={caseSignatures(r)} next={ids[(ids.indexOf(id) + 1) % ids.length]!} />
    </>
  );
}
