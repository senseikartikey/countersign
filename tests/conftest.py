import shutil
from pathlib import Path

import pytest

from countersign.bench.faults import FAULTS
from countersign.bench.scenario import Scenario, build


@pytest.fixture(scope="session")
def bench_root():
    # Colima only shares the home folder with its VM.
    root = Path.home() / ".cache" / "countersign" / "test"
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    yield root
    shutil.rmtree(root, ignore_errors=True)


@pytest.fixture(scope="session")
def built(bench_root):
    cache = {}

    def get(fault):
        if fault not in cache:
            cache[fault] = build(Scenario(fault), bench_root)
        return cache[fault]

    return get


def pytest_generate_tests(metafunc):
    if "fault" in metafunc.fixturenames:
        metafunc.parametrize("fault", list(FAULTS))
