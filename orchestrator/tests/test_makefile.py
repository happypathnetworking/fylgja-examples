"""The `Makefile`'s contract tiers, named alike: each names its source in the target, in the marker, and in what the
target selects, so that none reads as every source's and runs one (fylgja-core's D-141). And its stops, which remove a
source's volumes on a make command line's word alone.
"""

from __future__ import annotations

import re
import subprocess
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ("infrahub", "netbox")


def _recipe(target: str) -> list[str]:
    """The lines of `target`'s recipe in the `Makefile`; none where it has no rule."""
    found = re.search(rf"^{re.escape(target)}:.*\n((?:\t.*\n)*)", (ROOT / "Makefile").read_text(), re.MULTILINE)
    return found[1].splitlines() if found else []


def _options(home: str) -> tuple[set[str], str]:
    """The contract markers `home`'s pytest declares, and its `addopts`."""
    options = tomllib.loads((ROOT / home / "pyproject.toml").read_text())["tool"]["pytest"]["ini_options"]
    names = {marker.partition(":")[0] for marker in options["markers"]}
    return {name for name in names if name.startswith("contract")}, options["addopts"]


@pytest.mark.parametrize("source", SOURCES)
def test_a_contract_target_selects_its_own_marker_where_its_tests_are(source: str) -> None:
    assert [(line.split()[1], line.split()[-3:]) for line in _recipe(f"contract-{source}")] == [
        (source, ["-m", f"contract_{source}", "tests/contract"]),
        ("orchestrator", ["-m", f"contract_{source}", f"tests/contract_{source}"]),
    ]


def test_every_contract_marker_names_its_source_and_is_deselected() -> None:
    for home, sources in (("infrahub", SOURCES[:1]), ("netbox", SOURCES[1:]), ("orchestrator", SOURCES)):
        markers, addopts = _options(home)
        assert markers == {f"contract_{source}" for source in sources}, home
        assert all(f"not {marker}" in addopts for marker in markers), home


def test_no_contract_tier_is_named_for_none() -> None:
    phony = (ROOT / "Makefile").read_text().split("\n\n")[1].split()
    assert "contract-infrahub" in phony, "the parse is blind"
    assert "contract" not in phony and not _recipe("contract")


@pytest.mark.parametrize("source", SOURCES)
def test_each_tiers_tests_are_given_the_marker_its_target_selects(source: str) -> None:
    """A mark left at another name is deselected by nothing, and its live tests run under `make test`."""
    for tier in (ROOT / source / "tests" / "contract", ROOT / "orchestrator" / "tests" / f"contract_{source}"):
        given = re.findall(r"add_marker\(pytest\.mark\.(\w+)\)", (tier / "conftest.py").read_text())
        assert given == [f"contract_{source}"], tier


@pytest.mark.parametrize("stop", ["infrahub-down", "netbox-down", "demo-down"])
def test_a_stop_purges_on_the_command_lines_word_alone(stop: str, tmp_path: Path) -> None:
    """Printed by `make -n`, which runs nothing. The environment is the test's own: under `make test` the caller's
    holds make's names, which would be read here."""

    def printed(*words: str, **environ: str) -> str:
        argv = ["make", "-n", "-C", str(ROOT), stop, f"LOCAL={tmp_path}", *words]
        env = {"PATH": "/usr/bin:/bin"} | environ
        return subprocess.run(argv, env=env, capture_output=True, text=True, check=True, timeout=30).stdout

    assert "scripts/" in printed(), "the parse is blind"
    assert "--purge" not in printed()
    assert "--purge" not in printed(PURGE="1")
    assert "--purge" not in printed("PURGE=yes")
    assert "--purge" in printed("PURGE=1")


ORDER = (
    "infrahub-up", "infrahub-down", "infrahub-register", "infrahub-seed",
    "netbox-up", "netbox-down", "netbox-seed", "netbox-hook", "netbox-change",
)  # fmt: skip
"""Every source's own targets in the one order the `Makefile`, its `.PHONY` and `CONTRIBUTING.md`'s table give them."""


def test_the_sources_targets_have_one_order_and_each_sources_stand_together() -> None:
    makefile = (ROOT / "Makefile").read_text()
    phony = makefile[makefile.index(".PHONY:") : makefile.index("\n\n", makefile.index(".PHONY:"))].split()
    rules = re.findall(r"^([a-z-]+):(?!=)", makefile, re.MULTILINE)
    rows = re.findall(r"^\| `make ([a-z-]+)", (ROOT / "CONTRIBUTING.md").read_text(), re.MULTILINE)
    for where, named in ((".PHONY", phony), ("the rules", rules), ("the table", rows)):
        own = [name for name in named if name != "\\" and not name.endswith("-given")]
        start = own.index(ORDER[0])
        assert tuple(own[start : start + len(ORDER)]) == ORDER, where


def test_every_recipe_reaches_the_venv_through_its_variable() -> None:
    recipes = [line for line in (ROOT / "Makefile").read_text().splitlines() if line.startswith("\t")]
    assert any("$(VENV)/bin" in line for line in recipes), "the parse is blind"
    by_hand = [line.strip() for line in recipes if ".venv/bin" in line.replace("$(LOCAL)/infrahub/.venv/bin", "")]
    assert not by_hand, by_hand
