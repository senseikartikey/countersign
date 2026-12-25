// Draws the diagrams with Archify (https://archify.si, Apache-2.0).
//
//   ARCHIFY=/path/to/archify/archify node diagrams/build.mjs
//
// The .json files here are the source. For each one this writes the interactive version to
// public/diagrams, a copy for the documentation to docs/diagrams, and a bare drawing to
// data/diagrams, which the pages place inline and colour with their own styles.
import { execFileSync } from "node:child_process";
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const archify = process.env.ARCHIFY;
if (!archify) throw new Error("Set ARCHIFY to the archify folder of a checkout of github.com/tt-a1i/archify");
const here = fileURLToPath(new URL(".", import.meta.url));
const [pages, docs, inline] = ["../public/diagrams", "../../docs/diagrams", "../data/diagrams"].map((d) => join(here, d));
for (const d of [pages, docs, inline]) mkdirSync(d, { recursive: true });
const work = mkdtempSync(join(tmpdir(), "diagrams-"));

/** Only the drawing: no fonts, styles, notices or legend, cropped to what is left, with ids that can share a page. */
function bare(svg, name) {
  let s = svg.replace(/^<\?xml[^>]*>\s*/, "").replace(/<style[\s\S]*?<\/style>|<style\/>|<metadata[\s\S]*?<\/metadata>|<!--[\s\S]*?-->|<pattern[\s\S]*?<\/pattern>/g, "");
  s = s.replace(/<(title|desc) id="archify[^>]*>[\s\S]*?<\/\1>/g, "").replace(/<rect[^>]*(c-bg-rect|url\(#grid\))[^>]*\/>/g, "");
  const legend = s.search(/<g data-legend(=""|>|\s)/);
  if (legend > 0) s = `${s.slice(0, legend)}</svg>`;
  s = s.replace(/ (data-(?!node-id|edge-id|edge-from|edge-to)[\w-]+|lang|aria-labelledby|filter|tabindex|role)="[^"]*"/g, "");
  s = s.replace(/(?<=\s)id="([^"]+)"/g, `id="${name}-$1"`).replace(/url\(#([^)]+)\)/g, `url(#${name}-$1)`);
  const body = s.replace(/<defs>[\s\S]*?<\/defs>/g, "");
  const xs = [], ys = [];
  const num = (tag, key) => Number(tag.match(new RegExp(`\\s${key}="(-?[\\d.]+)"`))?.[1]);
  for (const [tag] of body.matchAll(/<(rect|text|circle)\b[^>]*>/g)) {
    if (tag.startsWith("<rect")) { if (!(num(tag, "width") > 40)) continue; xs.push(num(tag, "x"), num(tag, "x") + num(tag, "width")); ys.push(num(tag, "y"), num(tag, "y") + num(tag, "height")); }
    else if (tag.startsWith("<text")) { xs.push(num(tag, "x")); ys.push(num(tag, "y") - 11, num(tag, "y") + 4); }
  }
  for (const [, d] of body.matchAll(/\sd="([^"]+)"[^>]*class="a-/g)) {
    const n = [...d.matchAll(/(-?[\d.]+)[ ,](-?[\d.]+)/g)];
    for (const [, x, y] of n) { xs.push(Number(x)); ys.push(Number(y)); }
  }
  const [l, r, t, b] = [Math.min(...xs.filter(Number.isFinite)) - 12, Math.max(...xs.filter(Number.isFinite)) + 6, Math.min(...ys.filter(Number.isFinite)) - 6, Math.max(...ys.filter(Number.isFinite)) + 6].map(Math.round);
  s = s.replace(/<svg[^>]*>/, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${l} ${t} ${r - l} ${b - t}" width="${r - l}" height="${b - t}" aria-hidden="true">`);
  return s.replace(/\n\s*\n+/g, "\n").replace(/^\s+/gm, "").trim() + "\n";
}

const only = process.argv.slice(2);
for (const file of readdirSync(here).filter((f) => f.endsWith(".json"))) {
  const [name, type] = file.split(".");
  if (only.length && !only.includes(name)) continue;
  const html = join(work, `${name}.html`), svg = join(work, `${name}.svg`);
  try {
    execFileSync("node", [join(archify, "bin/archify.mjs"), "finalize", type, join(here, file), html, "--quality", "showcase", "--json"], { encoding: "utf8" });
  } catch (e) {
    console.error(`${name}: ${String(e.stdout).slice(0, 3000)}`);
    process.exitCode = 1;
    continue;
  }
  execFileSync("node", [join(archify, "bin/export-svg.mjs"), html, svg, "auto"]);
  copyFileSync(html, join(pages, `${name}.html`));
  copyFileSync(svg, join(docs, `${name}.svg`));
  const drawing = bare(readFileSync(svg, "utf8"), name);
  writeFileSync(join(inline, `${name}.svg`), drawing);
  console.log(name, `${Math.round(drawing.length / 1024)} KB inline`, drawing.match(/viewBox="[^"]*"/)[0]);
}
for (const f of ["LICENSE", "NOTICE"]) copyFileSync(join(archify, "..", f), join(pages, `ARCHIFY-${f}.txt`));
