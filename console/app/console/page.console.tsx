import { redirect } from "next/navigation";
import { Head } from "@/components/Head";
import { Queue } from "@/components/console/Queue";
import { current } from "@/lib/session.console";
import { leave } from "./actions.console";

export const metadata = { title: "Console" };

export default async function Console() {
  const session = await current();
  if (!session) redirect("/console/sign-in");
  return (
    <>
      <Head title="Incidents">
        <form action={leave} className="row small"><span>Signed in as {session.person.name}</span><button className="text-button">Sign out</button></form>
      </Head>
      <div className="wrap page-body"><Queue /></div>
    </>
  );
}
