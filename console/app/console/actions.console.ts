"use server";

import { redirect } from "next/navigation";
import { signIn, signOut } from "@/lib/session.console";

export async function enter(_: string, form: FormData): Promise<string> {
  let person;
  try {
    person = await signIn(String(form.get("name") ?? ""), String(form.get("password") ?? ""));
  } catch {
    return "The control plane is not running. Start it with make start, then try again.";
  }
  if (!person) return "That name and password do not match.";
  redirect("/console");
}

export async function leave() {
  await signOut();
  redirect("/console/sign-in");
}
