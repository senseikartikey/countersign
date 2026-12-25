"""Prove that the way events travel cannot change the report. Needs `make up-full` and `make control`. No AI.

The same hospital events are sent four ways. Each time main must not move until the pipeline runs, and then gold must equal
a build that never saw Kafka. Last, a pipeline run is killed halfway: main must not have moved, and the lock must be free.
    once        in order
    again       every event a second time, in random order, with malformed messages in between
    killed      from an empty table; the service is killed after writing and before telling Kafka, so it writes again
    lake down   from an empty table, while the catalog is stopped for a while
    run killed  the pipeline run, not the ingest service, dies

python -m countersign.bench.stream
"""

from __future__ import annotations

import os
import random
import signal
import subprocess
import sys
import time
from pathlib import Path

from confluent_kafka import Consumer, ConsumerGroupTopicPartitions, KafkaException, TopicPartition
from confluent_kafka.admin import AdminClient

from ..lake.tables import connect, publish, snapshot
from ..runner.lock import pipeline_lock
from ..runner.refresh import LANDING, RUN, landed, refresh, restart_landing
from ..simulator.stream import KAFKA, TOPIC, broken, messages, send
from ..workers.base import PIPELINE_REPO, nessie, room
from .grader import compare_gold
from .run import CACHE
from .scenario import Scenario, build

HOME = Path(__file__).resolve().parents[3]
DEAD = f"{TOPIC}.dead"
BROKEN = 60


class Ingest:
    def __init__(self):
        self.log = (CACHE / "stream-ingest.log").open("w")
        self.process = None

    def start(self):
        jar = next((HOME / "ingest" / "target").glob("ingest-*.jar"))
        java = f"{os.environ['JAVA_HOME']}/bin/java" if "JAVA_HOME" in os.environ else "java"
        self.process = subprocess.Popen([java, "-Xmx384m", "--enable-native-access=ALL-UNNAMED", "-jar", str(jar)],
                                        stdout=self.log, stderr=self.log)  # fmt: skip

    def must_live(self):
        if self.process.poll() is not None:
            raise AssertionError(f"the ingest service stopped by itself; see {self.log.name}")

    def kill(self):
        if self.process:
            self.process.send_signal(signal.SIGKILL)
            self.process.wait()


def _ends(topic: str) -> dict[int, int]:
    c = Consumer({"bootstrap.servers": KAFKA, "group.id": "stream-check"})
    try:
        parts = c.list_topics(topic, timeout=10).topics[topic].partitions
        return {p: c.get_watermark_offsets(TopicPartition(topic, p), timeout=10)[1] for p in parts}
    finally:
        c.close()


def _stored() -> dict[int, int]:
    """How far the ingest service says it has come."""
    admin = AdminClient({"bootstrap.servers": KAFKA})  # must outlive the call, or its answer never arrives
    ask = ConsumerGroupTopicPartitions("ingest")
    try:
        answer = admin.list_consumer_group_offsets([ask])["ingest"].result(20)
    except KafkaException:  # the group is still being set up; ask again
        return {}
    return {t.partition: t.offset for t in answer.topic_partitions if t.topic == TOPIC and t.offset >= 0}


def forget(offsets: dict[int, int]) -> None:
    """Put the ingest group back to `offsets`. Kafka allows it only once it has noticed that the dead service is gone."""
    admin = AdminClient({"bootstrap.servers": KAFKA})
    back = ConsumerGroupTopicPartitions("ingest", [TopicPartition(TOPIC, p, o) for p, o in offsets.items()])
    until = time.monotonic() + 120
    while True:
        try:
            done = admin.alter_consumer_group_offsets([back])["ingest"].result(20)
            if not any(t.error for t in done.topic_partitions):
                return
        except KafkaException:
            pass
        if time.monotonic() > until:
            raise TimeoutError("Kafka still thinks the killed service is alive")
        time.sleep(2)


def wait_until_read(ingest: Ingest, seconds: float = 300) -> None:
    ends, until = _ends(TOPIC), time.monotonic() + seconds
    while time.monotonic() < until:
        ingest.must_live()
        done = _stored()
        if all(done.get(p, 0) >= end for p, end in ends.items()):
            return
        time.sleep(1)
    raise TimeoutError(f"the ingest service stopped at {_stored()} of {ends}")


def empty() -> None:
    con = connect(nessie(), LANDING)
    con.execute("DELETE FROM lake.bronze.raw_ed_events")
    con.close()
    assert landed() == 0


def gold_is_right(twin: Path, main_was: str) -> None:
    assert nessie().head("main") == main_was, "events moved main; that would void an approval"
    refresh()
    with room("stream") as here:
        snapshot(nessie(), "main", here / "main.duckdb", ("gold",))
        diff = compare_gold(here / "main.duckdb", twin)
    assert diff.same, f"gold differs: {diff}"


def main() -> None:
    built = build(Scenario("patient_surge", seed=1), CACHE / "stream")  # a healthy pipeline, whatever its name says
    twin = built.answer / "twin.duckdb"
    subprocess.run(["rm", "-rf", str(PIPELINE_REPO)], check=True)
    subprocess.run(["git", "clone", "-q", "--bare", str(built.pipeline), str(PIPELINE_REPO)], check=True)
    publish(nessie(), "main", built.warehouse, ("bronze", "silver", "gold", "published"))
    restart_landing(nessie())
    empty()
    sent, ingest = messages(built.warehouse), Ingest()
    print(f"{len(sent)} events", flush=True)
    try:
        ingest.start()
        while TOPIC not in AdminClient({"bootstrap.servers": KAFKA}).list_topics(timeout=10).topics:
            ingest.must_live()
            time.sleep(1)

        began, at_rest = time.monotonic(), nessie().head("main")
        send(sent)
        wait_until_read(ingest)
        assert landed() == len(sent), f"{landed()} rows"
        gold_is_right(twin, at_rest)
        print(f"once       ok  {landed()} rows ({time.monotonic() - began:.0f}s)", flush=True)

        refused, at_rest = sum(_ends(DEAD).values()), nessie().head("main")
        mess = sent + broken(sent, BROKEN, seed=1)
        random.Random(1).shuffle(mess)
        send(mess)
        wait_until_read(ingest)
        refused = sum(_ends(DEAD).values()) - refused
        assert refused == BROKEN, f"{refused} refused, expected {BROKEN}"
        gold_is_right(twin, at_rest)
        print(f"again      ok  {landed()} rows, {refused} refused", flush=True)

        empty()
        before, at_rest = _stored(), nessie().head("main")
        send(sent)
        while landed() == 0:  # let it get into the middle of the work
            time.sleep(0.2)
        ingest.kill()
        at_death = landed()
        # The bad moment is after the write and before Kafka hears of it. A kill rarely lands there, so make it so.
        forget(before)
        ingest.start()
        wait_until_read(ingest)
        assert landed() == len(sent) + at_death, f"expected {at_death} rows twice, found {landed()} rows"
        gold_is_right(twin, at_rest)
        print(f"killed     ok  died at {at_death} rows, ended with {landed()}", flush=True)

        empty()
        at_rest = nessie().head("main")
        compose = ["docker", "compose", "-f", "infra/compose.yml", "--env-file", "infra/.env"]
        subprocess.run([*compose, "stop", "nessie"], cwd=HOME, check=True, capture_output=True)
        before = _stored()
        send(sent)
        time.sleep(15)
        ingest.must_live()
        assert _stored() == before, "it moved on without having stored anything"
        subprocess.run([*compose, "up", "-d", "--wait", "nessie"], cwd=HOME, check=True, capture_output=True)
        wait_until_read(ingest)
        assert "will be tried again" in Path(ingest.log.name).read_text(), "it did not say that the lake was down"
        gold_is_right(twin, at_rest)
        print(f"lake down  ok  {landed()} rows", flush=True)

        at_rest = nessie().head("main")
        run = subprocess.Popen([sys.executable, "-m", "countersign.runner.refresh"], cwd=HOME)
        while not any(b.startswith(RUN) for b in nessie().branches()):
            time.sleep(0.1)
        time.sleep(2)  # it is copying or building now
        assert run.poll() is None, "the run was over before it could be killed"
        run.kill()
        run.wait()
        assert nessie().head("main") == at_rest, "half a run reached main"
        with pipeline_lock("stream-check", patience=10):
            pass
        gold_is_right(twin, at_rest)
        assert not any(b.startswith(RUN) for b in nessie().branches()), "the dead run's branch is still there"
        print("run killed ok  main did not move, the lock was free, and the next run cleaned up", flush=True)
    except (AssertionError, TimeoutError) as why:
        sys.exit(f"BROKEN: {why!r}")
    finally:
        ingest.kill()


if __name__ == "__main__":
    main()
