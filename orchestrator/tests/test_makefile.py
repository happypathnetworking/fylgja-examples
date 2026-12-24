"""The `Makefile`'s contract tiers, named alike: each names its source in the target, in the marker, and in what the
target selects, so that none reads as every source's and runs one (fylgja-core's D-141).
"""

from __future__ import annotations

import re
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
