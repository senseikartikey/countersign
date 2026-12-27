type Props = { title: string; lede?: React.ReactNode; aside?: React.ReactNode; id?: string; children: React.ReactNode };

/** A heading on the dark page, then a coloured panel that runs from guide line to guide line. */
export function Section({ title, lede, aside, id, children }: Props) {
  return (
    <section className="sec" id={id}>
      <div className="sec-head pad">
        <div><h2>{title}</h2>{lede && <p className="lede">{lede}</p>}</div>
        {aside}
      </div>
      {children}
    </section>
  );
}
