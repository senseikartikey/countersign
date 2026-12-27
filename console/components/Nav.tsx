"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [
  ["/cases", "Cases"], ["/benchmark", "Benchmark"], ["/how-it-works", "How it works"],
  ...(process.env.NEXT_PUBLIC_CONSOLE ? [["/console", "Console"]] : []),
] as [string, string][];

export function Nav() {
  const path = usePathname();
  return (
    <header className="top">
      <div className="frame pad">
        <Link href="/" className="brand">countersign</Link>
        <nav aria-label="Main">
          {PAGES.map(([href, name]) => <Link key={href} href={href} aria-current={path.startsWith(href) ? "page" : undefined}>{name}</Link>)}
        </nav>
        <Link className="button" href="/#sign">Sign a case</Link>
      </div>
    </header>
  );
}
