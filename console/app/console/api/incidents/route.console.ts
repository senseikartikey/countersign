import { control, current } from "@/lib/session.console";

export async function GET() {
  const session = await current();
  if (!session) return new Response(null, { status: 401 });
  try {
    const answer = await control("/incidents", session.authorization);
    return new Response(answer.body, { status: answer.status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
  } catch {
    return new Response(null, { status: 502 });
  }
}
