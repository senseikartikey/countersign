"use client";

import { useEffect, useRef, useState } from "react";
import { linePath, ticks } from "@/lib/chart";
import type { Changes, Point, Symptom } from "@/lib/types";
import { day, hospital, metric, unit, value } from "@/lib/words";

type Key = "before" | "after" | "truth";
const LINES: { key: Key; name: string; colour: string }[] = [
  { key: "truth", name: "What really happened", colour: "var(--truth)" },
  { key: "before", name: "As reported", colour: "var(--stop)" },
  { key: "after", name: "With the patch", colour: "var(--sign)" },
];
const HEIGHT = 270;
const PAD = { top: 26, right: 12, bottom: 30, left: 48 };

export function SymptomChart({ changes, symptom, show }: { changes: Changes; symptom: Symptom; show: Key[] }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(960);
  const [at, setAt] = useState<number | null>(null);

  useEffect(() => {
    const seen = new ResizeObserver(([entry]) => entry && setWidth(Math.max(280, entry.contentRect.width)));
    if (box.current) seen.observe(box.current);
    return () => seen.disconnect();
  }, []);

  const points = changes.series;
  const lines = LINES.filter((l) => show.includes(l.key) && points.some((p) => p[l.key] !== undefined && p[l.key] !== null));
  const max = Math.max(...points.flatMap((p) => lines.map((l) => p[l.key] ?? 0)));
  const scale = ticks(unit(changes.metric) === "share" ? max * 100 : max).map((t) => (unit(changes.metric) === "share" ? t / 100 : t));
  const top = scale.at(-1)!;
  const step = (width - PAD.left - PAD.right) / Math.max(1, points.length - 1);
  const x = (i: number) => PAD.left + i * step;
  const y = (v: number) => HEIGHT - PAD.bottom - (v / top) * (HEIGHT - PAD.top - PAD.bottom);
  const first = points.findIndex((p) => p.day >= symptom.first_day);
  const last = points.findLastIndex((p) => p.day <= symptom.last_day);
  const every = Math.ceil(points.length / Math.max(2, Math.floor(width / 110)));

  const near = (clientX: number) => {
    const left = box.current!.getBoundingClientRect().left;
    setAt(Math.min(points.length - 1, Math.max(0, Math.round((clientX - left - PAD.left) / step))));
  };
  const onKey = (e: React.KeyboardEvent) => {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    if (!move) return;
    e.preventDefault();
    setAt((i) => Math.min(points.length - 1, Math.max(0, (i ?? first) + move)));
  };
  const hit: Point | undefined = at === null ? undefined : points[at];
  const title = `${metric(changes.metric)}, ${hospital(changes.facility)}`;

  return (
    <figure className="chart">
      <figcaption>
        <span className="title">{title}</span>
        <span className="legend">
          {lines.map((l) => (
            <span key={l.key}><i className={l.key} style={{ borderColor: l.colour }} />{l.name}</span>
          ))}
        </span>
      </figcaption>
      <div
        className="plot" ref={box} tabIndex={0} role="group" aria-label={`Chart: ${title}. Use the left and right arrow keys to read each day.`}
        onPointerMove={(e) => near(e.clientX)} onPointerDown={(e) => near(e.clientX)} onPointerLeave={() => setAt(null)}
        onKeyDown={onKey} onFocus={(e) => e.currentTarget.matches(":focus-visible") && setAt(first)} onBlur={() => setAt(null)}
      >
        <svg viewBox={`0 0 ${width} ${HEIGHT}`} height={HEIGHT} aria-hidden="true">
          {first >= 0 && last >= first && (
            <>
              <rect x={x(first) - step / 2} width={Math.min(x(last) + step / 2, width) - x(first) + step / 2} y={PAD.top - 18} height={HEIGHT - PAD.top - PAD.bottom + 18} fill="var(--wash)" />
              <text className="on" x={x(first) - step / 2 + 8} y={PAD.top - 3}>Alert</text>
            </>
          )}
          {scale.map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} stroke="var(--rule)" />
              <text x={PAD.left - 10} y={y(t) + 4} textAnchor="end">{unit(changes.metric) === "share" ? `${Math.round(t * 100)}%` : t.toLocaleString("en-US")}</text>
            </g>
          ))}
          {points.map((p, i) => i % every === 0 && i <= points.length - 1 && (
            <text key={p.day} x={x(i)} y={HEIGHT - 8} textAnchor={i === 0 ? "start" : i > points.length - 2 ? "end" : "middle"}>{day(p.day)}</text>
          ))}
          {hit && <line x1={x(at!)} x2={x(at!)} y1={PAD.top} y2={HEIGHT - PAD.bottom} stroke="var(--rule-strong)" />}
          {lines.map((l) => (
            <path key={l.key} d={linePath(points.map((p) => p[l.key]), x, y)} fill="none" stroke={l.colour} strokeWidth={l.key === "truth" ? 8 : 2} strokeLinejoin="round" strokeLinecap="round" />
          ))}
          {hit && lines.map((l) => {
            const v = hit[l.key];
            return v === null || v === undefined ? null : <circle key={l.key} cx={x(at!)} cy={y(v)} r={5} fill={l.colour} stroke="var(--paper)" strokeWidth={2} />;
          })}
        </svg>
        {hit && (
          <div className="tip" role="status" style={x(at!) > width / 2 ? { right: width - x(at!) + 14 } : { left: x(at!) + 14 }}>
            {day(hit.day, true)}
            {lines.toReversed().map((l) => (
              <div key={l.key}><i className={l.key} style={{ borderColor: l.colour }} /><b>{value(hit[l.key], changes.metric)}</b> {l.name.toLowerCase()}</div>
            ))}
          </div>
        )}
      </div>
      <details className="more">
        <summary>Show as a table</summary>
        <div className="scroll">
          <table>
            <thead><tr><th scope="col">Day</th>{lines.map((l) => <th scope="col" className="num" key={l.key}>{l.name}</th>)}</tr></thead>
            <tbody>{points.map((p) => <tr key={p.day}><td>{day(p.day)}</td>{lines.map((l) => <td className="num" key={l.key}>{value(p[l.key], changes.metric)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}
