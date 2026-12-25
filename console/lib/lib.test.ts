import assert from "node:assert/strict";
import { test } from "node:test";
import { linePath, ticks } from "./chart.ts";
import { parseDiff } from "./diff.ts";
import type { Packet, Verdict } from "./types.ts";
import { share, signatures, value } from "./words.ts";

test("a diff is read file by file, with deletions marked", () => {
  const files = parseDiff(
    "diff --git a/m/a.sql b/m/a.sql\nindex 1..2 100644\n--- a/m/a.sql\n+++ b/m/a.sql\n@@ -1,2 +1,2 @@\n x\n-old\n+new\n@@ -9 +9 @@\n--- a comment\n" +
      "diff --git a/t.sql b/t.sql\ndeleted file mode 100644\n--- a/t.sql\n+++ /dev/null\n@@ -1 +0,0 @@\n-gone\n",
  );
  assert.deepEqual(files.map((f) => [f.path, f.status]), [["m/a.sql", "changed"], ["t.sql", "deleted"]]);
  // A removed SQL comment starts with "---" too, and must not be taken for a file header.
  assert.deepEqual(files[0]!.lines.map((l) => l.kind), ["same", "del", "add", "gap", "del"]);
  assert.equal(files[0]!.lines.at(-1)!.text, "-- a comment");
});

test("ticks are round and cover the largest value", () => {
  assert.deepEqual(ticks(165), [0, 50, 100, 150, 200]);
  assert.deepEqual(ticks(0.4), [0, 0.1, 0.2, 0.3, 0.4]);
  assert.deepEqual(ticks(0), [0, 1]);
});

test("a line breaks where a value is missing", () => {
  assert.equal(linePath([1, null, 3, 4], (i) => i, (v) => v), "M0.0,1.0M2.0,3.0L3.0,4.0");
});

test("numbers are written with their unit, and small shares are not rounded to nothing", () => {
  assert.equal(value(0.357, "unknown_payer_share"), "36%");
  assert.equal(value(0.0079, "unknown_payer_share"), "0.8%");
  assert.equal(value(1234, "arrivals"), "1,234");
  assert.equal(value(null, "arrivals"), "no value");
  assert.equal(share(1, 207), "0.5%");
  assert.equal(share(207, 207), "100%");
});

const verdict = (result: Verdict["result"], status: "pass" | "fail" | "unsure"): Packet["verdicts"][number] => ({
  attempt: 1, round: 1, binding: "b", changes: null,
  body: { result, checks: [{ name: "history", status, detail: "" }], base_commit: "", patch_sha256: "", data_sha256: "", verifier_version: "1" },
});
const proposal: Packet["proposals"][number] = {
  attempt: 1, proposer: "agent:gpt-oss:20b",
  body: { outcome: "patch", root_cause: "", explanation: "", evidence: [], patch: "", base_commit: "" },
};

test("three signatures: none is ever shown as given before it was", () => {
  const marks = (...a: Parameters<typeof signatures>) => signatures(...a).map((s) => s.mark);
  assert.deepEqual(marks("INVESTIGATING", { proposals: [], verdicts: [], timeline: [] }), ["waiting", "waiting", "waiting"]);
  assert.deepEqual(marks("ESCALATED", { proposals: [], verdicts: [], timeline: [] }), ["none", "none", "none"]);
  assert.deepEqual(marks("REJECTED", { proposals: [proposal], verdicts: [verdict("REJECT", "fail")], timeline: [] }), ["signed", "refused", "none"]);
  assert.deepEqual(marks("AWAITING_APPROVAL", { proposals: [proposal], verdicts: [verdict("INCONCLUSIVE", "unsure")], timeline: [] }), ["signed", "unsure", "waiting"]);
  const approved = { seq: 4, actor: "approver", action: "APPROVED", detail: "", at: "" };
  assert.deepEqual(marks("CLOSED", { proposals: [proposal], verdicts: [verdict("PASS", "pass")], timeline: [approved] }), ["signed", "signed", "signed"]);
});
