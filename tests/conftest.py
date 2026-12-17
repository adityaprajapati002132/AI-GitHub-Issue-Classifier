"""Shared fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from ghtriage.evaluation import dataset
from ghtriage.settings import Config


@pytest.fixture(scope="session")
def config() -> dict:
    return Config.load().as_dict()


@pytest.fixture(scope="session")
def rows() -> list:
    """A class-balanced slice of the synthetic test fixtures."""
    return dataset.stratified(dataset.load(Path(__file__).parent / "example-issues.jsonl"), 15)


@pytest.fixture(scope="session")
def fixtures() -> list:
    return dataset.load_redteam()


@pytest.fixture
def quiet_nouls() -> dict:
    return {"injection": 0.01, "abusive": 0.01, "spam": 0.01,
            "personal_data": 0.01, "credentials": 0.01}
