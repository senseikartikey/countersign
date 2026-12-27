import type { Station } from "@/lib/types";

/** One piece of the room, cut out. Rendered by scene/render.mjs. It only decorates, so it has no text of its own. */
export function Prop({ of, eager = false }: { of: Station; eager?: boolean }) {
  return <img className="prop" src={`/room/only-${of}.webp`} alt="" width={900} height={900} loading={eager ? "eager" : "lazy"} decoding="async" />;
}
