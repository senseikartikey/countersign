import { redirect } from "next/navigation";
import { LiveIncident } from "@/components/console/LiveIncident";
import { current } from "@/lib/session.console";

export const metadata = { title: "Incident" };

export default async function IncidentPage({ params }: { params: Promise<{ id: string }> }) {
  const session = await current();
  if (!session) redirect("/console/sign-in");
  return <LiveIncident id={(await params).id} person={session.person} />;
}
