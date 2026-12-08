"""One version string: pyproject.toml holds it, and what repeats it agrees.

The README's status line and the changelog's newest entry name the release a
reader is looking at, and both drifted from the package before. They are
checked against pyproject.toml, the one place the version is written; the
package and its documentation read it from the installed distribution.
"""

from __future__ import annotations

import importlib.metadata
import re
from pathlib import Path

import protea_contracts

ROOT = Path(__file__).resolve().parents[1]


def _declared() -> str:
    """The version pyproject.toml declares: the first ``version`` key, [tool.poetry]'s."""
    declared = re.search(
        r'^version = "(\d+\.\d+\.\d+)"$',
        (ROOT / "pyproject.toml").read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert declared is not None, "pyproject.toml declares no version"
    return declared.group(1)


def test_the_readme_status_names_the_declared_version() -> None:
    status = re.search(
        r"^\*\*Status:\*\* v(\d+\.\d+\.\d+),",
        (ROOT / "README.md").read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert status is not None, "the README has no status line"
    assert status.group(1) == _declared()


def test_the_newest_changelog_entry_is_the_declared_version() -> None:
    entry = re.search(
        r"^## \[(\d+\.\d+\.\d+)\]",
        (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert entry is not None, "the changelog has no release entry"
    assert entry.group(1) == _declared()


def test_the_package_writes_no_version_of_its_own() -> None:
    try:
        installed = importlib.metadata.version("protea-contracts")
    except importlib.metadata.PackageNotFoundError:
        installed = "0+unknown"
    assert protea_contracts.__version__ == installed
    source = (ROOT / "src" / "protea_contracts" / "__init__.py").read_text(encoding="utf-8")
    assert not re.search(r"__version__\s*=\s*[\"']\d+\.\d+", source)
