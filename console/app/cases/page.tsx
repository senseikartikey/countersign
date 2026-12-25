import type { Metadata } from "next";
import { CaseList } from "@/components/CaseList";
import { replays } from "@/lib/data";

export const metadata: Metadata = { title: "Cases" };

export default function Cases() {
  return (
    <>
      <h1 className="page">Recorded cases</h1>
      <p className="lede" style={{ marginBottom: 36 }}>
        Read what the agent did and what the verifier found, then decide. You see the truth after you have signed.
      </p>
      <CaseList cases={replays()} />
    </>
  );
}
