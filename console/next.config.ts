import type { NextConfig } from "next";

// Two builds from one codebase. The public site is plain files with no server behind it.
// Pages named *.console.tsx exist only in the local console, so the public build cannot contain them.
const isConsole = process.env.CONSOLE === "1";

const config: NextConfig = {
  output: isConsole ? undefined : "export",
  distDir: isConsole ? ".next-console" : ".next",
  pageExtensions: isConsole ? ["console.tsx", "console.ts", "tsx", "ts"] : ["tsx", "ts"],
  env: { NEXT_PUBLIC_CONSOLE: isConsole ? "1" : "" },
  poweredByHeader: false,
  devIndicators: false,
};

export default config;
