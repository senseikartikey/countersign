import type { Metadata } from "next";
import { CaseList } from "@/components/CaseList";
import { Head } from "@/components/Head";
import { replays } from "@/lib/data";

export const metadata: Metadata = { title: "Cases" };

export default function Cases() {
  return (
    <>
      <Head title="Recorded cases">Read what the agent did and what the verifier found, then decide. You see the truth after you have signed.</Head>
      <div className="wrap page-body"><CaseList cases={replays()} /></div>
    </>
  );
}
