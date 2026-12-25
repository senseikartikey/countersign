"""The policy check alone: a patch must not read the evidence that is there to check it."""

import subprocess

import pytest

from countersign.verifier.code import changed_files, check_policy

MODEL = "models/gold/fct_ed_daily.sql"


@pytest.fixture
def project(tmp_path):
    (tmp_path / "models/gold").mkdir(parents=True)
    (tmp_path / MODEL).write_text("select 1 as arrivals")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
    for args in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "start"]):
        subprocess.run([*git, *args], cwd=tmp_path, check=True)
    return tmp_path


@pytest.mark.parametrize("source, status", [
    ("{{ source('bronze', 'raw_control_totals') }}", "fail"),
    ("{{ source('bronze', 'raw_source_changelog') }}", "fail"),
    ("bronze.raw_control_totals", "fail"),
    ("read_csv('/etc/passwd')", "fail"),
    ("{{ source('bronze', 'raw_ed_events') }}", "pass"),
])  # fmt: skip
def test_a_patch_may_not_copy_the_expected_answer(project, source, status):
    (project / MODEL).write_text(f"select count(*) as arrivals from {source} as x")
    assert check_policy(project, changed_files(project)).status == status


def test_a_patch_may_not_touch_the_tests(project):
    (project / "models/schema.yml").write_text("models: []")
    assert check_policy(project, changed_files(project)).status == "fail"
