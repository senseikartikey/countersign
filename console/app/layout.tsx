import "@fontsource-variable/instrument-sans/wdth.css";
import "@fontsource/dm-mono/400.css";
import "@fontsource/dm-mono/500.css";
import type { Metadata, Viewport } from "next";
import { Nav } from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Countersign", template: "%s · Countersign" },
  description: "An AI agent repairs data errors that no test catches. An independent verifier has to prove each repair, and a person decides.",
};
export const viewport: Viewport = { themeColor: "#262828" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">Skip to the content</a>
        <div className="page-dark">
          <Nav />
          <main id="main" className="frame">{children}</main>
        </div>
        <footer className="foot">
          <p className="wordmark" aria-hidden="true">countersign</p>
          <div className="foot-notes">
            <p>The hospitals, patients and faults are simulated. The agent&rsquo;s work is recorded from real runs of a free model on a laptop.</p>
            <p>Diagrams drawn with <a href="https://archify.si">Archify</a>. Made by <a href="https://kartikeypatel.com">Kartikey Patel</a>.</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
