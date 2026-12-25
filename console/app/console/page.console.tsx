import { redirect } from "next/navigation";
import { Queue } from "@/components/console/Queue";
import { current } from "@/lib/session.console";
import { leave } from "./actions.console";

export const metadata = { title: "Console" };

export default async function Console() {
  const session = await current();
  if (!session) redirect("/console/sign-in");
  return (
    <>
      <div className="row" style={{ justifyContent: "space-between", marginBottom: 32 }}>
        <h1 className="page">Incidents</h1>
        <form action={leave} className="row small"><span className="muted">Signed in as {session.person.name}</span><button className="text-button">Sign out</button></form>
      </div>
      <Queue />
    </>
  );
}
