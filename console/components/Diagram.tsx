import { diagram } from "@/lib/data";

type Props = { name: string; label: string; children?: React.ReactNode };

/** A diagram in the page's own colours. The link opens the same diagram in Archify's viewer, where it can be explored. */
export function Diagram({ name, label, children }: Props) {
  return (
    <figure className="panel figure-map">
      <div className="diagram scroll" role="img" aria-label={label} dangerouslySetInnerHTML={{ __html: diagram(name) }} />
      <figcaption>
        {children && <p>{children}</p>}
        <a href={`/diagrams/${name}.html`} target="_blank" rel="noopener">Explore this diagram</a>
      </figcaption>
    </figure>
  );
}
