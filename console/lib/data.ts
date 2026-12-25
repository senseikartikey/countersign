import "server-only";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import type { AgentRow, Benchmark, Replay } from "./types";

/** Written by `python -m countersign.bench.export`. Read once, while the pages are being built. */
const DATA = join(process.cwd(), "data");
const read = <T,>(file: string) => JSON.parse(readFileSync(join(DATA, file), "utf8")) as T;

export const benchmark = () => read<Benchmark>("benchmark.json");
export const agents = () => read<AgentRow[]>("agents.json");
export const caseIds = () => readdirSync(join(DATA, "replays")).map((f) => f.replace(".json", "")).sort();
export const replay = (id: string) => read<Replay>(join("replays", `${id}.json`));
export const replays = () => caseIds().map(replay);
