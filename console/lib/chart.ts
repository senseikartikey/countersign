/** Round, evenly spaced ticks from zero to just above the largest value. */
export function ticks(max: number, about = 4): number[] {
  if (!(max > 0)) return [0, 1];
  const raw = max / about;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw)!;
  const out = [0];
  while (out.at(-1)! < max) out.push(Number((out.length * step).toPrecision(12)));
  return out;
}

/** An SVG path that breaks where there is no value instead of drawing across the gap. */
export function linePath(values: (number | null | undefined)[], x: (i: number) => number, y: (v: number) => number): string {
  let path = "";
  let open = false;
  values.forEach((v, i) => {
    if (v === null || v === undefined) {
      open = false;
      return;
    }
    path += `${open ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
    open = true;
  });
  return path;
}
