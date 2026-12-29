from pathlib import Path

import pytest

from codegraph.examples import __path__  # type: ignore[attr-defined]


@pytest.fixture
def demo_repository() -> Path:
    return Path(__path__[0]) / "demo_repository"
