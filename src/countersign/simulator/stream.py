"""Send a warehouse's hospital events to Kafka, as the hospitals would. Can also misbehave on purpose.

python -m countersign.simulator.stream <warehouse.duckdb> [--shuffle SEED] [--broken 25]
"""

from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

from confluent_kafka import Producer

from ..warehouse import open_warehouse

TOPIC = "ed.events"
KAFKA = os.environ.get("KAFKA", "127.0.0.1:9092")


def messages(warehouse: Path) -> list[tuple[str, bytes]]:
    """(key, value) for every event. Keyed by visit, so one visit's events stay in order."""
    con = open_warehouse(warehouse, read_only=True)
    try:
        rows = con.execute(
            """SELECT encounter_id, to_json(struct_pack(event_id, facility_code, encounter_id, patient_key, event_type,
                   event_ts_local := strftime(event_ts_local, '%Y-%m-%dT%H:%M:%S.%f'), acuity_code, payer_code,
                   disposition_code, batch_date := batch_date::VARCHAR,
                   received_at := strftime(received_at, '%Y-%m-%dT%H:%M:%S.%f')))::VARCHAR
               FROM bronze.raw_ed_events ORDER BY received_at, event_id"""
        ).fetchall()
    finally:
        con.close()
    return [(key, value.encode()) for key, value in rows]


def broken(good: list[tuple[str, bytes]], count: int, seed: int) -> list[tuple[str, bytes]]:
    """Messages no contract should let in, made from real ones."""
    rng = random.Random(seed)
    out = []
    for i in range(count):
        key, value = rng.choice(good)
        event = json.loads(value)
        if i % 3 == 0:
            out.append((key, value[: len(value) // 2]))  # cut off on the way
            continue
        if i % 3 == 1:
            del event["event_id"]
        else:
            event["event_ts_local"] = "yesterday"
        out.append((key, json.dumps(event).encode()))
    return out


def send(batch: list[tuple[str, bytes]], topic: str = TOPIC) -> None:
    lost = []
    producer = Producer({"bootstrap.servers": KAFKA, "enable.idempotence": True, "linger.ms": 20})
    for key, value in batch:
        while True:
            try:
                producer.produce(topic, value, key, on_delivery=lambda err, _: err and lost.append(err))
                break
            except BufferError:  # the local queue is full; let it drain
                producer.poll(0.5)
        producer.poll(0)
    if producer.flush(60) or lost:
        raise RuntimeError(f"Kafka did not take every event: {lost[:1]}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("warehouse", type=Path)
    p.add_argument("--shuffle", type=int, metavar="SEED", help="send in random order")
    p.add_argument("--broken", type=int, default=0, help="also send this many malformed messages")
    a = p.parse_args()
    good = messages(a.warehouse)
    batch = good + broken(good, a.broken, a.shuffle or 0)
    if a.shuffle is not None:
        random.Random(a.shuffle).shuffle(batch)
    send(batch)
    print(f"sent {len(good)} events and {a.broken} broken ones")


if __name__ == "__main__":
    main()
