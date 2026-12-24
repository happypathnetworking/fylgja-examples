"""A make variable that was renamed is refused by the name it had, wherever it is given, in one line that says its new
name: make ignores a variable it does not read, so the old name would be passed over for the default without a word.

`make -n` prints each target's command and runs none of it.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RENAMED = {
    "REF": ("INFRAHUB_REF", ("infrahub-register", "infrahub-demo")),
    "SEED_BRANCH": ("INFRAHUB_BRANCH", ("infrahub-seed", "infrahub-demo")),
    "PROPOSED_CHANGE": ("INFRAHUB_PROPOSED_CHANGE", ("infrahub-seed", "infrahub-demo")),
}
CASES = [(old, new, target) for old, (new, targets) in RENAMED.items() for target in targets]


def _make(target: str, *given: str, **environment: str) -> subprocess.CompletedProcess[str]:
    """`make -n target`, `given` on its command line and `environment` around it, with none of the names around it,
    and a `local/` and a venv that are not there, as on a fresh clone: what a target would first build is printed."""
    outside = {"MAKEFLAGS", "MAKELEVEL", "MAKEOVERRIDES", "MFLAGS", *RENAMED, *(new for new, _ in RENAMED.values())}
    kept = {k: v for k, v in os.environ.items() if k not in outside}
    return subprocess.run(
        ["make", "-n", target, "LOCAL=/nonexistent", "VENV=/nonexistent/venv", *given],
        cwd=ROOT, env=kept | environment, capture_output=True, text=True, check=False,
    )  # fmt: skip


@pytest.mark.parametrize(("old", "new", "target"), CASES)
def test_the_old_name_is_refused_with_the_new_one_before_anything_is_built(old: str, new: str, target: str) -> None:
    for ran in (_make(target, f"{old}=x"), _make(target, **{old: "x"})):
        assert ran.returncode == 2 and not ran.stdout, ran.stdout
        assert len(ran.stderr.splitlines()) == 1 and f"{old} is now {new}" in ran.stderr, ran.stderr


def test_no_branch_to_register_is_refused_before_anything_is_built() -> None:
    ran = _make("infrahub-register", "INFRAHUB_REF=")
    assert ran.returncode == 2 and not ran.stdout, ran.stdout
    assert len(ran.stderr.splitlines()) == 1 and "INFRAHUB_REF is empty" in ran.stderr, ran.stderr


def test_each_new_name_is_read() -> None:
    assert "--ref read-by-make " in _make("infrahub-register", "INFRAHUB_REF=read-by-make").stdout
    assert "--ref='read-by-make'" in _make("infrahub-demo", "INFRAHUB_REF=read-by-make").stdout
    assert "--branch read-by-make " in _make("infrahub-seed", "INFRAHUB_BRANCH=read-by-make").stdout
    assert "--proposed-change" in _make("infrahub-seed", "INFRAHUB_PROPOSED_CHANGE=1").stdout


@pytest.mark.parametrize("target", ["lint", "infrahub-down", "netbox-demo", "demo-down"])
def test_an_old_name_a_shell_still_holds_stops_no_other_target(target: str) -> None:
    ran = _make(target, **dict.fromkeys(RENAMED, "x"))
    assert ran.returncode == 0, ran.stderr
