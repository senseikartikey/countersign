import { control, current } from "@/lib/session.console";

/** The browser talks to this, and this talks to the control plane. Only these three paths exist. */
const READ = /^inc-[a-z0-9-]{1,80}(\/transcripts\/\d{1,2})?$/;
const DECIDE = /^inc-[a-z0-9-]{1,80}\/decision$/;

type Context = { params: Promise<{ path: string[] }> };

async function pass(context: Context, allowed: RegExp, init?: RequestInit): Promise<Response> {
  const session = await current();
  if (!session) return new Response(null, { status: 401 });
  const path = (await context.params).path.join("/");
  if (!allowed.test(path)) return new Response(null, { status: 404 });
  try {
    const answer = await control(`/incidents/${path}`, session.authorization, init);
    return new Response(answer.body, { status: answer.status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" } });
  } catch {
    return new Response(null, { status: 502 });
  }
}

export const GET = (_: Request, context: Context) => pass(context, READ);

export async function POST(request: Request, context: Context) {
  // The cookie is SameSite=Strict already. This also refuses a page on another local port, which counts as the same site.
  if (request.headers.get("origin") !== `http://${request.headers.get("host")}`) return new Response(null, { status: 403 });
  return pass(context, DECIDE, { method: "POST", body: await request.text() });
}
