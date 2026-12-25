"""The answer key must be out of reach by construction, not by good behaviour."""

import ast
from pathlib import Path

SRC = Path(__file__).parents[1] / "src" / "countersign"


def imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            package = ["countersign", *path.relative_to(SRC).parent.parts]
            base = package[: len(package) - node.level + 1] if node.level else []
            module = ".".join([*base, *([node.module] if node.module else [])])
            found |= {module} | {f"{module}.{a.name}" for a in node.names}
    return found


def test_only_the_benchmark_imports_the_benchmark():
    offenders = [
        str(p.relative_to(SRC))
        for p in SRC.rglob("*.py")
        if p.relative_to(SRC).parts[0] != "bench" and any(i.startswith("countersign.bench") for i in imports(p))
    ]
    assert not offenders


def test_the_check_itself_works():
    assert "countersign.runner.dbt" in imports(SRC / "bench" / "scenario.py")


def test_the_agent_can_reach_only_the_contracts_and_itself():
    for path in (SRC / "agent").rglob("*.py"):
        ours = {i for i in imports(path) if i.startswith("countersign.")}
        assert all(i.startswith(("countersign.contracts", "countersign.agent")) for i in ours), path.name


def test_the_verifier_shares_nothing_with_the_agent_or_the_benchmark():
    for path in (SRC / "verifier").rglob("*.py"):
        assert not any(
            i.startswith(("countersign.bench", "countersign.agent", "countersign.simulator")) for i in imports(path)
        )
