"""Tests for gluon."""

import re
from pathlib import Path

from stability_nexus import __version__


def test_version_matches_pyproject() -> None:
    """The package version agrees with pyproject.toml, the source semantic-release bumps."""
    pyproject = (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text()
    match = re.search(r'^version = "(.+)"$', pyproject, re.MULTILINE)
    assert match is not None
    assert __version__ == match.group(1)
