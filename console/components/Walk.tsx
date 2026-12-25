"use client";

import { useEffect, useRef, useState } from "react";

export type Stop = { who: "agent" | "verifier" | "person" | "machine"; title: string; nodes: string[]; edges: string[]; body: React.ReactNode };

/** One incident, step by step, beside the map of the system. The map lights up whoever holds the incident. */
export function Walk({ map, label, stops }: { map: string; label: string; stops: Stop[] }) {
  const root = useRef<HTMLDivElement>(null);
  const pane = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState(0);
  // The same object every time, or React would write the drawing again and lose the lights.
  const [drawing] = useState({ __html: map });

  useEffect(() => {
    const items = [...root.current!.querySelectorAll<HTMLElement>("[data-stop]")];
    const seen = new IntersectionObserver(
      (entries) => entries.forEach((e) => e.isIntersecting && setAt(Number((e.target as HTMLElement).dataset.stop))),
      { rootMargin: "-52% 0px -47% 0px" },
    );
    items.forEach((i) => seen.observe(i));
    return () => seen.disconnect();
  }, []);

  useEffect(() => {
    const { nodes, edges } = stops[at]!;
    const svg = pane.current!.querySelector("svg")!;
    svg.querySelectorAll("[data-node-id]").forEach((n) => n.classList.toggle("lit", nodes.includes(n.getAttribute("data-node-id")!)));
    svg.querySelectorAll("[data-edge-id]").forEach((e) => e.classList.toggle("lit", edges.includes(e.getAttribute("data-edge-id")!)));
    svg.classList.add("lighting");

    // On a small screen the whole map would be too small to read, so it moves to the lit part instead.
    const place = () => {
      const box = pane.current!;
      if (svg.clientWidth <= box.clientWidth + 1) return void (svg.style.transform = "");
      const k = svg.clientWidth / svg.viewBox.baseVal.width;
      const { x: left, y: top } = svg.viewBox.baseVal;
      const rects = nodes.map((n) => (svg.querySelector(`[data-node-id="${n}"]`) as SVGGElement).getBBox());
      const mid = (lo: number, hi: number) => (lo + hi) / 2;
      const cx = (mid(Math.min(...rects.map((r) => r.x)), Math.max(...rects.map((r) => r.x + r.width))) - left) * k;
      const cy = (mid(Math.min(...rects.map((r) => r.y)), Math.max(...rects.map((r) => r.y + r.height))) - top) * k;
      svg.style.transform = `translate(${Math.round(box.clientWidth / 2 - cx)}px, ${Math.round(box.clientHeight / 2 - cy)}px)`;
    };
    place();
    addEventListener("resize", place);
    return () => removeEventListener("resize", place);
  }, [at, stops]);

  return (
    <div className="walk" ref={root}>
      <div className="walk-map">
        <div className="diagram" ref={pane} role="img" aria-label={label} dangerouslySetInnerHTML={drawing} />
        <div className="walk-count" aria-hidden="true">
          <span>{at + 1} of {stops.length}</span>
          <span className="walk-bar"><i style={{ transform: `scaleX(${(at + 1) / stops.length})` }} /></span>
        </div>
      </div>
      <ol className="walk-steps">
        {stops.map((s, i) => (
          <li key={s.title} data-stop={i} className={i === at ? "now" : undefined}>
            <h3>{s.title}</h3>
            {s.body}
          </li>
        ))}
      </ol>
    </div>
  );
}
