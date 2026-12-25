import "@fontsource-variable/host-grotesk";
import type { Metadata } from "next";
import { Nav } from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Countersign", template: "%s · Countersign" },
  description: "An AI agent repairs data errors that no test catches. An independent verifier has to prove each repair, and a person decides.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">Skip to the content</a>
        <Nav />
        <main id="main">{children}</main>
        <footer className="foot">
          <div className="wrap">
            <p>The hospitals, patients and faults are simulated. The agent&rsquo;s work is recorded from real runs of a free model on a laptop.</p>
            <p>Diagrams drawn with <a href="https://archify.si">Archify</a>.</p>
            <p>Made by <a href="https://kartikeypatel.com">Kartikey Patel</a>.</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
