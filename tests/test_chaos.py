"""The crash tests themselves: a service that died between two cases must be running again before the next one."""

import sys

from countersign.bench import chaos


def test_a_service_that_died_unnoticed_is_started_again(monkeypatch, tmp_path):
    waited = []
    monkeypatch.setattr(chaos, "LOGS", tmp_path)
    monkeypatch.setattr(chaos, "control_is_up", lambda: waited.append(True))
    control = chaos.Service("control", [sys.executable, "-c", "import time; time.sleep(60)"], {})
    control.start()
    try:
        chaos.revive({"control": control})
        assert not waited, "a running service is left alone"
        control.kill()
        chaos.revive({"control": control})
        assert waited and not control.died()
    finally:
        control.kill()
