"""Where the data lives.

Under a src layout the package no longer sits next to config/ and evals/, and
once it is pip-installed it may not sit anywhere near them. So paths are
resolved at runtime, in this order:

  1. an explicit environment override (GHTRIAGE_HOME, GHTRIAGE_CONFIG, ...)
  2. the nearest ancestor of the working directory containing pyproject.toml
  3. the working directory

That keeps `python -m ghtriage` working from a checkout, `ghtriage` working as
an installed console script, and the GitHub Action working from whatever
directory it happens to start in.
"""

from __future__ import annotations

import os
import pathlib
from functools import lru_cache

MARKER = "pyproject.toml"


@lru_cache(maxsize=1)
def project_root() -> pathlib.Path:
    override = os.environ.get("GHTRIAGE_HOME")
    if override:
        return pathlib.Path(override).resolve()

    here = pathlib.Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / MARKER).exists():
            return candidate
    return here


def _resolve(env_var: str, *parts: str) -> pathlib.Path:
    override = os.environ.get(env_var)
    if override:
        return pathlib.Path(override).resolve()
    return project_root().joinpath(*parts)


def config_file() -> pathlib.Path:
    return _resolve("GHTRIAGE_CONFIG", "config", "default.json")


def evals_dir() -> pathlib.Path:
    return _resolve("GHTRIAGE_EVALS", "evals")


def dataset_file() -> pathlib.Path:
    return _resolve("GHTRIAGE_DATASET", "evals", "datasets", "vscode-issues.jsonl")


def redteam_file() -> pathlib.Path:
    return _resolve("GHTRIAGE_REDTEAM", "evals", "fixtures", "redteam.jsonl")


def thresholds_file() -> pathlib.Path:
    return _resolve("GHTRIAGE_THRESHOLDS", "evals", "thresholds.json")


def results_dir() -> pathlib.Path:
    return evals_dir() / "results"


def env_file() -> pathlib.Path:
    return project_root() / ".env"
