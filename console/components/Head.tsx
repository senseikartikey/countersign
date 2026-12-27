import type { Station } from "@/lib/types";
import { Prop } from "./Prop";

/** The top of every inner page, with the part of the room that the page is about. */
export function Head({ title, children, prop }: { title: string; children?: React.ReactNode; prop?: Station }) {
  return (
    <header className={`head-band pad${prop ? " with-prop" : ""}`}>
      <div>
        <h1 className="page">{title}</h1>
        {children && <div className="lede">{children}</div>}
      </div>
      {prop && <Prop of={prop} eager />}
    </header>
  );
}
