"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Spots, Station } from "@/lib/types";
import { Room } from "./Room";

export type Stop = { at: Station; title: string; tag: string; body: React.ReactNode };
type Props = { hero: React.ReactNode; title: string; stops: Stop[]; spots: Spots; wrong: string; right: string };

const ROOMY = "(min-width: 1000px) and (min-height: 720px)";

/**
 * One error, step by step, beside the room. On a large screen the log stays in place and scrolling opens one entry
 * after the other. On a small one, or without JavaScript, every entry is open and the page simply scrolls.
 */
export function Story({ hero, title, stops, spots, wrong, right }: Props) {
  const track = useRef<HTMLDivElement>(null);
  const room = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState(-1);
  const [pinned, setPinned] = useState(false);
  const [ready, setReady] = useState(false);

  const top = () => document.querySelector(".top")!.getBoundingClientRect().height;

  useEffect(() => {
    const roomy = matchMedia(ROOMY);
    let frame = 0;
    const look = () => {
      frame = 0;
      const box = track.current!.getBoundingClientRect();
      if (box.top > innerHeight * 0.55) return setAt(-1);
      if (roomy.matches) {
        const range = box.height - (innerHeight - top());
        return setAt(Math.min(stops.length - 1, Math.max(0, Math.floor(((top() - box.top) / range) * stops.length))));
      }
      // The entry being read is the one that has passed a line a little below the picture.
      const picture = room.current!.getBoundingClientRect().bottom;
      const line = picture > 0 && picture < innerHeight ? picture + (innerHeight - picture) * 0.4 : innerHeight * 0.5;
      const items = [...track.current!.querySelectorAll("[data-stop]")];
      setAt(Math.max(0, items.findLastIndex((i) => i.getBoundingClientRect().top < line)));
    };
    const later = () => { frame ||= requestAnimationFrame(look); };
    const fit = () => { setPinned(roomy.matches); later(); };
    fit();
    setReady(true);
    addEventListener("scroll", later, { passive: true });
    addEventListener("resize", later);
    roomy.addEventListener("change", fit);
    return () => { cancelAnimationFrame(frame); removeEventListener("scroll", later); removeEventListener("resize", later); roomy.removeEventListener("change", fit); };
  }, [stops.length]);

  const open = useCallback((i: number) => {
    const box = track.current!.getBoundingClientRect();
    const range = box.height - (innerHeight - top());
    scrollTo({ top: scrollY + box.top - top() + ((i + 0.5) / stops.length) * range });
  }, [stops.length]);

  const stop = at >= 0 ? stops[at] : undefined;
  const mended = at === stops.length - 1;
  return (
    <div className={`story${pinned ? " pinned" : ""}`}>
      <div className="story-text">
        <div className="hero pad">{hero}</div>
        <div className="track" ref={track} id="follow">
          <section className="log pad">
            <h2>{title}</h2>
            <ol>
              {stops.map((s, i) => {
                const now = pinned && i === Math.max(0, at);
                return (
                  <li key={s.title} data-stop={i} className={`entry ${s.at}${!pinned || now ? " open" : ""}${i < at ? " past" : ""}`}>
                    <h3>
                      {pinned
                        ? <button onClick={() => open(i)} aria-expanded={now}><i /><span>{s.title}</span><b>{i <= at ? s.tag : ""}</b></button>
                        : <span className="entry-title"><i /><span>{s.title}</span></span>}
                    </h3>
                    {(!pinned || now) && <div className="entry-body">{s.body}</div>}
                  </li>
                );
              })}
            </ol>
            <p className={`total${mended ? " mended" : ""}`}>
              <span>{mended ? "Arrivals once it is merged" : "Arrivals in the report"}</span><b>{mended ? right : wrong}</b><span className="counted">The hospital counted {right}</span>
            </p>
          </section>
        </div>
      </div>
      <div className="story-room" ref={room}><Room stations={stops.map((s) => s.at)} lit={stop?.at ?? null} ready={ready} tag={stop?.tag} spots={spots} /></div>
    </div>
  );
}
