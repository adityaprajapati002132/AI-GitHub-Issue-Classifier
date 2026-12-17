"""Configuration and environment.

Two things that used to be scattered: loading .env, and loading config.json.
Both now go through here so every entrypoint sees the same values, and so a
test can point at a different config without monkeypatching a module global.
"""

from __future__ import annotations

import json
import os
import pathlib
from dataclasses import dataclass

from ghtriage import paths


def load_env(path: pathlib.Path | None = None) -> None:
    """Fill gaps in os.environ from a .env file. Real env vars always win."""
    path = path or paths.env_file()
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class Config:
    """The repo-shaped half of the configuration, from config/default.json."""

    eval_repo: str
    areas_tuned_for: str | None
    repo: str
    areas: dict
    types: dict
    severity: list
    truth_labels: dict

    @classmethod
    def load(cls, path: pathlib.Path | None = None) -> Config:
        raw = json.loads((path or paths.config_file()).read_text(encoding="utf-8"))
        missing = {"repo", "areas", "types", "severity"} - set(raw)
        if missing:
            raise ValueError(f"config is missing required keys: {sorted(missing)}")
        return cls(
            eval_repo=raw.get("eval_repo") or raw["repo"],
            areas_tuned_for=raw.get("areas_tuned_for"),
            repo=raw["repo"],
            areas=raw["areas"],
            types=raw["types"],
            severity=raw["severity"],
            truth_labels=raw.get("truth_labels", {}),
        )

    def as_dict(self) -> dict:
        """Plain-dict view, for code that predates the dataclass."""
        return {
            "eval_repo": self.eval_repo, "areas_tuned_for": self.areas_tuned_for,
            "repo": self.repo, "areas": self.areas, "types": self.types,
            "severity": self.severity, "truth_labels": self.truth_labels,
        }


def api_key() -> str | None:
    return os.environ.get("TYPESAFE_API_KEY")


def github_token() -> str | None:
    return os.environ.get("GITHUB_TOKEN")
