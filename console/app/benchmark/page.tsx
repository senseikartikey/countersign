import type { Metadata } from "next";
import Link from "next/link";
import { GateBars } from "@/components/GateBars";
import { Head } from "@/components/Head";
import { Repairs } from "@/components/Repairs";
import { agents, benchmark } from "@/lib/data";
import type { AgentRow, GateSet } from "@/lib/types";
import { share } from "@/lib/words";

export const metadata: Metadata = { title: "Benchmark" };

function Pair({ set }: { set: GateSet }) {
  return (
    <div className="two" style={{ marginTop: 32 }}>
      <div><h3 style={{ marginBottom: 20 }}>Wrong repairs let through</h3><GateBars set={set} group="wrong" /></div>
      <div><h3 style={{ marginBottom: 20 }}>Right repairs let through</h3><GateBars set={set} group="right" good /></div>
    </div>
  );
}

export default function BenchmarkPage() {
  const b = benchmark();
  const { seen, unseen } = b.sets;
  const rows = agents();
  const sum = (of: (r: AgentRow) => number) => rows.reduce((n, r) => n + of(r), 0);
  const total = (s: GateSet) => s.gates.trust.wrong.of + s.gates.trust.right.of + s.gates.trust.cheat.of;
  return (
    <>
      <Head title="How often is it wrong?">
        An agent proposes repairs for errors that no test catches. This measures how many wrong ones get through if you trust the agent, rely on
        the pipeline&rsquo;s own dbt tests, or ask a verifier that contains no AI.
      </Head>
      <div className="wrap page-body">

      <section>
        <h2>On faults it had never seen</h2>
        <p className="lede">
          Four kinds of fault, written after the verifier was frozen and run once: {total(unseen)} submissions over {unseen.scenarios} generated histories.
        </p>
        <Pair set={unseen} />
        <div className="prose" style={{ marginTop: 32 }}>
          <p>
            It let one wrong answer through. But it also refused every right patch: the four right answers that passed only asked a person for help.
            Two of its checks assume that what a hospital sends is true. In these faults the hospital had sent something wrong, so a right repair
            disagreed with the source.
          </p>
          <p>The verifier has not been changed since. A better version has to prove itself on new faults.</p>
        </div>
      </section>

      <section>
        <h2>On the faults it was built with</h2>
        <p className="lede">Five kinds of fault, on random histories it had not seen: {total(seen)} submissions over {seen.scenarios} histories.</p>
        <Pair set={seen} />
        <p className="prose" style={{ marginTop: 32 }}>
          This looks perfect, and it flatters the verifier: I had these five faults in front of me while I built it.
        </p>
      </section>

      {rows.length > 0 && (
        <section>
          <h2>What a real model does</h2>
          <p className="lede">
            The repairs above come from a library, so there are enough of them to measure the gates. These are real runs of a free model on a laptop,
            with twelve kinds of fault, three histories each and three tries at each.
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Faults</th><th scope="col" className="num">Runs</th><th scope="col" className="num">Right</th>
                  <th scope="col" className="num">Gave up</th><th scope="col" className="num">Wrong</th><th scope="col" className="num">Wrong, called proven</th>
                  <th scope="col" className="num">Wrong, refused</th><th scope="col" className="num">Wrong, sent on with a warning</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.model + r.set}>
                    <td>{r.set === "seen" ? "Known" : "New"}</td><td className="num">{r.runs}</td>
                    <td className="num">{r.right} ({share(r.right, r.runs)})</td><td className="num">{r.runs - r.submitted}</td>
                    <td className="num">{r.submitted - r.right}</td><td className="num">{r.wrong.proven}</td><td className="num">{r.wrong.refused}</td><td className="num">{r.wrong.warned}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="prose" style={{ marginTop: 24 }}>
            <p>
              The model is {rows[0]!.model}. It wrote {sum((r) => r.wrong.patches)} wrong patches, and {sum((r) => r.wrong.patchesPassTests)} of them passed every dbt test. A warning is weaker than a refusal: a person sees the answer,
              marked as not proven, and could still approve it.
            </p>
            <p>
              Not counted: {sum((r) => r.undetected)} runs where the detector saw nothing, so there was nothing to investigate, and {sum((r) => r.modelErrors)} where the model&rsquo;s output could not
              be read. <Link href="/cases">The recorded cases</Link> are the first run of the first history for each fault, right or wrong.
            </p>
          </div>
        </section>
      )}

      <section>
        <h2>Look at every repair</h2>
        <p className="lede">Pick a fault, open a repair, and read what it changes and what stopped it. Cheats may give the right numbers and must still be refused.</p>
        <div style={{ marginTop: 28 }}><Repairs benchmark={{ faults: b.faults, repairs: b.repairs }} /></div>
      </section>

      <section>
        <h2>What this does not show</h2>
        <div className="prose">
          <ul>
            <li>I invented the faults, the wrong repairs and the verifier. I also knew how the verifier works when I wrote the four new faults.</li>
            <li>An error that nobody notices never reaches the verifier. One of the four new faults went undetected in all four of its histories.</li>
            <li>There is one report, one fault at a time, and three simulated hospitals.</li>
            <li>Nothing here can see a repair that is right for these days and wrong next month.</li>
          </ul>
        </div>
      </section>
      </div>
    </>
  );
}
