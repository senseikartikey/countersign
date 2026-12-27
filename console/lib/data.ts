import "server-only";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import type { AgentRow, Benchmark, Replay, Spots } from "./types";

/** Written by `python -m countersign.bench.export`. Read once, while the pages are being built. */
const DATA = join(process.cwd(), "data");
const read = <T,>(file: string) => JSON.parse(readFileSync(join(DATA, file), "utf8")) as T;

export const benchmark = () => read<Benchmark>("benchmark.json");
export const agents = () => read<AgentRow[]>("agents.json");
export const caseIds = () => readdirSync(join(DATA, "replays")).map((f) => f.replace(".json", "")).sort();
export const replay = (id: string) => read<Replay>(join("replays", `${id}.json`));
export const replays = () => caseIds().map(replay);

/** Where the labels hang in the 3D room. Written by scene/render.mjs. */
export const spots = () => read<Spots>("room.json");

/** Drawings made by diagrams/build.mjs. They are ours, so they may go into the page as they are. */
export const diagram = (name: string) => readFileSync(join(DATA, "diagrams", `${name}.svg`), "utf8");

/** The case that the home page walks through: one wrong report, one right patch, every check held. */
export function featured() {
  const r = replays().find((c) => c.answer.title === "Two payer records are valid at once" && c.answer.right && c.packet.verdicts[0]?.body.result === "PASS");
  if (!r) throw new Error("The home page needs the recorded case of the doubled payer record.");
  return r;
}

/** A quote is only allowed on the site if the recording really contains it. Returns the step it comes from. */
export function quoted(r: Replay, words: string): number {
  const at = r.transcripts["1"]!.steps.findIndex((s) => s.thinking.includes(words) || s.text.includes(words));
  if (at < 0) throw new Error(`Not in the recording: ${words}`);
  return at + 1;
}
