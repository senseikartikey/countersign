import "server-only";
import { randomUUID } from "node:crypto";
import { cookies } from "next/headers";

/**
 * Console sign-in. The browser holds only a random id. The password stays in this process and is passed on to the
 * control plane, which decides what each person may do.
 */
export type Person = { name: string; canDecide: boolean };
type Session = { person: Person; authorization: string; until: number };

const COOKIE = "countersign";
const HOURS = 8;
const CONTROL = process.env.CONTROL_URL ?? "http://127.0.0.1:8090";
// Next.js may load this file more than once, so the sessions hang on the process itself.
const sessions: Map<string, Session> = ((globalThis as Record<string, unknown>).countersignSessions ??= new Map()) as Map<string, Session>;

export const control = (path: string, authorization: string, init: RequestInit = {}) =>
  fetch(`${CONTROL}/api${path}`, {
    ...init, cache: "no-store", signal: AbortSignal.timeout(10_000),
    headers: { "Content-Type": "application/json", Authorization: authorization },
  });

export async function current(): Promise<Session | null> {
  const id = (await cookies()).get(COOKIE)?.value;
  const found = id ? sessions.get(id) : undefined;
  if (!id || !found) return null;
  if (found.until < Date.now()) {
    sessions.delete(id);
    return null;
  }
  return found;
}

/** Returns the person, or null if the control plane does not know them. Throws if it cannot be reached. */
export async function signIn(name: string, password: string): Promise<Person | null> {
  const authorization = `Basic ${Buffer.from(`${name}:${password}`).toString("base64")}`;
  const answer = await control("/me", authorization);
  if (answer.status === 401 || answer.status === 403) return null;
  if (!answer.ok) throw new Error(`the control plane answered ${answer.status}`);
  const person = (await answer.json()) as Person;
  const id = randomUUID();
  sessions.set(id, { person, authorization, until: Date.now() + HOURS * 3_600_000 });
  (await cookies()).set(COOKIE, id, { httpOnly: true, sameSite: "strict", path: "/console", maxAge: HOURS * 3600 });
  return person;
}

export async function signOut() {
  const jar = await cookies();
  sessions.delete(jar.get(COOKIE)?.value ?? "");
  jar.delete({ name: COOKIE, path: "/console" });
}
