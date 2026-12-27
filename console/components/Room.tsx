import type { Spots, Station } from "@/lib/types";

const SIZES = "(max-width: 999px) 100vw, 60vw";
const src = (name: string) => ({ src: `/room/${name}.webp`, srcSet: `/room/${name}-small.webp 900w, /room/${name}.webp 1920w` });

type Props = { stations: Station[]; lit: Station | null; ready: boolean; tag?: string; spots: Spots };

/** The room with every light on, or with one station lit. The other pictures are fetched once the page is running. */
export function Room({ stations, lit, ready, tag, spots }: Props) {
  return (
    <div className="room" role="img" aria-label="A hospital data room. Two beds and a report on the wall, a robot arm that holds a patch over a glass chamber, a green inspection gate, filing cabinets, a desk with an empty chair, and a row of servers.">
      <img {...src("all")} sizes={SIZES} alt="" width={1920} height={1500} className={lit ? "" : "on"} fetchPriority="high" />
      {ready && stations.map((s) => <img key={s} {...src(s)} sizes={SIZES} alt="" width={1920} height={1500} className={lit === s ? "on" : ""} data-station={s} />)}
      {lit && tag && <span key={lit} className="tag" aria-hidden="true" style={{ left: `min(${spots[lit][0]}%, 100% - 76px)`, top: `${spots[lit][1]}%` }}>{tag}</span>}
    </div>
  );
}
