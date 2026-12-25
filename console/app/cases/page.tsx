import type { Metadata } from "next";
import { CaseList } from "@/components/CaseList";
import { Head } from "@/components/Head";
import { replays } from "@/lib/data";

export const metadata: Metadata = { title: "Cases" };

export default function Cases() {
  return (
    <>
      <Head title="Recorded cases">Read what the agent did and what the verifier found, then decide. You see the truth after you have signed. These are the first run for each kind of fault, not a selection.</Head>
      <div className="wrap page-body"><CaseList cases={replays()} /></div>
    </>
  );
}
