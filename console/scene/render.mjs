// Renders the room to console/public/room. Needs a GPU and Google Chrome or Playwright's Chromium.
//   npm install && node render.mjs [--fast] [--out DIR] [picture ...]
// BROWSER_PATH picks a browser that is already installed.
import { createServer } from "node:http";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { chromium } from "playwright-core";
import sharp from "sharp";

const here = fileURLToPath(new URL(".", import.meta.url));
const args = process.argv.slice(2);
const fast = args.includes("--fast");
const at = args.indexOf("--out");
const out = at < 0 ? join(here, "../public/room") : args[at + 1];
const only = args.filter((a, i) => !a.startsWith("--") && !(at >= 0 && i === at + 1));
const stations = ["detector", "agent", "sandbox", "verifier", "records", "person", "main"];
const jobs = [
  { name: "all", lit: "all" }, ...stations.map((s) => ({ name: s, lit: s })),
  ...stations.map((s) => ({ name: `only-${s}`, lit: "all", alone: s })),
].filter((j) => !only.length || only.includes(j.name));

mkdirSync(out, { recursive: true });
const { outputFiles } = await build({ entryPoints: [join(here, "page.js")], bundle: true, format: "esm", write: false, logLevel: "error" });
const server = createServer((q, r) => {
  if (q.url === "/page.js") return void r.writeHead(200, { "Content-Type": "text/javascript" }).end(outputFiles[0].contents);
  r.writeHead(200, { "Content-Type": "text/html" }).end("<!doctype html><body><script type=module src=/page.js></script>");
}).listen(0, "127.0.0.1");
await new Promise((r) => server.once("listening", r));
const browser = await chromium.launch({ ...(process.env.BROWSER_PATH ? { executablePath: process.env.BROWSER_PATH } : { channel: "chromium" }), args: ["--enable-unsafe-webgpu", "--enable-gpu", "--use-angle=metal", "--ignore-gpu-blocklist"] });

for (const { name, ...job } of jobs) {
  const page = await browser.newPage();
  page.on("console", (m) => ["error", "warning"].includes(m.type()) && console.log("  page:", m.text().slice(0, 300)));
  page.on("pageerror", (e) => console.log("  page:", String(e).slice(0, 400)));
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.waitForFunction("window.ready", null, { timeout: 30000 });
  const [width, height] = job.alone ? [900, 900] : [1920, 1500];
  const k = fast ? 0.5 : 1, t = Date.now();
  const { url, spots } = await page.evaluate((o) => window.shoot(o), { ...job, width: width * k, height: height * k, samples: fast ? 60 : job.alone ? 500 : name === "all" ? 1600 : 800 });
  const png = Buffer.from(url.split(",")[1], "base64");
  const full = job.alone ? await sharp(await sharp(png).trim({ threshold: 4 }).toBuffer()).resize(860, 860, { fit: "contain", background: "#0000" }).extend({ top: 20, bottom: 20, left: 20, right: 20, background: "#0000" }).png().toBuffer() : png;
  await sharp(full).webp({ quality: 84, alphaQuality: 90, effort: 6 }).toFile(join(out, `${name}.webp`));
  if (!job.alone) await sharp(png).resize(900).webp({ quality: 80, alphaQuality: 88, effort: 6 }).toFile(join(out, `${name}-small.webp`));
  if (name === "all") writeFileSync(join(here, "../data/room.json"), JSON.stringify(spots, null, 1) + "\n");
  console.log(name, `${Math.round((Date.now() - t) / 1000)} s`);
  await page.close();
}
await browser.close();
server.close();
