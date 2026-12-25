export type DiffLine = { kind: "add" | "del" | "same" | "gap"; text: string };
export type DiffFile = { path: string; status: "changed" | "deleted" | "added"; lines: DiffLine[] };

/** Read a git diff into files and lines. Unknown lines are skipped, never guessed at. */
export function parseDiff(patch: string): DiffFile[] {
  const files: DiffFile[] = [];
  let file: DiffFile | undefined;
  let inHunk = false;
  for (const line of patch.split("\n")) {
    const start = /^diff --git a\/(.+) b\/(.+)$/.exec(line);
    if (start) {
      file = { path: start[2]!, status: "changed", lines: [] };
      files.push(file);
      inHunk = false;
    } else if (!file) {
      continue;
    } else if (line.startsWith("@@")) {
      if (file.lines.length) file.lines.push({ kind: "gap", text: "" });
      inHunk = true;
    } else if (!inHunk) {
      if (line.startsWith("deleted file")) file.status = "deleted";
      if (line.startsWith("new file")) file.status = "added";
    } else if (line.startsWith("+")) file.lines.push({ kind: "add", text: line.slice(1) });
    else if (line.startsWith("-")) file.lines.push({ kind: "del", text: line.slice(1) });
    else if (line.startsWith(" ")) file.lines.push({ kind: "same", text: line.slice(1) });
  }
  return files;
}
