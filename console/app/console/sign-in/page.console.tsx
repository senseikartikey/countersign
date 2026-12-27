"use client";

import { useActionState } from "react";
import { Prop } from "@/components/Prop";
import { enter } from "../actions.console";

export default function SignIn() {
  const [problem, submit, busy] = useActionState(enter, "");
  return (
    <div className="sign-in"><form action={submit} className="copy person stack">
      <h1 className="page">Sign in to the console</h1>
      <label className="field">Name<input name="name" autoComplete="username" required /></label>
      <label className="field">Password<input name="password" type="password" autoComplete="current-password" required /></label>
      {problem && <p className="error" role="alert">{problem}</p>}
      <button className="button" disabled={busy}>{busy ? "Signing in" : "Sign in"}</button>
    </form><Prop of="person" eager /></div>
  );
}
