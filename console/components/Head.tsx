/** The blue band at the top of every page. */
export function Head({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <header className="blue band">
      <div className="wrap">
        <h1 className="page">{title}</h1>
        {children && <div className="lede">{children}</div>}
      </div>
    </header>
  );
}
