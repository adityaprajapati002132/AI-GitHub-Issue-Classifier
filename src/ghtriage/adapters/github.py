"""GitHub REST, stdlib only.

Reading public issues needs no auth (60 requests/hour). A GITHUB_TOKEN raises
that to 5000/hour and is required to write labels back.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
UA = "jev-gh-triage/0.1"


class GitHubError(RuntimeError):
    pass


class RateLimit(GitHubError):
    pass


def _request(method: str, url: str, *, body=None, etag: str | None = None):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": UA,
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if etag:
        headers["If-None-Match"] = etag

    data = json.dumps(body).encode() if body is not None else None
    if data:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = resp.read()
            return (
                json.loads(payload) if payload else None,
                resp.headers.get("ETag"),
                dict(resp.headers),
            )
    except urllib.error.HTTPError as exc:
        if exc.code == 304:  # not modified; nothing new since last poll
            return None, etag, dict(exc.headers)
        if exc.code in (403, 429) and exc.headers.get("X-RateLimit-Remaining") == "0":
            reset = exc.headers.get("X-RateLimit-Reset", "?")
            raise RateLimit(
                f"GitHub rate limit exhausted (resets at epoch {reset}). "
                "Set GITHUB_TOKEN in .env to go from 60 to 5000 requests/hour."
            ) from exc
        raise GitHubError(f"{exc.code} {exc.reason} for {url}: {exc.read()[:300].decode(errors='replace')}") from exc


def list_issues(repo: str, *, state: str = "open", per_page: int = 20,
                labels: str | None = None, etag: str | None = None):
    """Newest issues first. Pull requests are filtered out -- /issues returns both."""
    params = {
        "state": state,
        "sort": "created",
        "direction": "desc",
        "per_page": str(per_page),
    }
    if labels:
        params["labels"] = labels
    url = f"{API}/repos/{repo}/issues?{urllib.parse.urlencode(params)}"
    data, new_etag, headers = _request("GET", url, etag=etag)
    if data is None:
        return None, new_etag, headers  # 304, unchanged
    issues = [i for i in data if "pull_request" not in i]
    return issues, new_etag, headers


def get_issue(repo: str, number: int) -> dict:
    data, _, _ = _request("GET", f"{API}/repos/{repo}/issues/{number}")
    return data


def add_labels(repo: str, number: int, labels: list[str]) -> list[str]:
    if not os.environ.get("GITHUB_TOKEN"):
        raise GitHubError("GITHUB_TOKEN is required to write labels.")
    data, _, _ = _request(
        "POST", f"{API}/repos/{repo}/issues/{number}/labels", body={"labels": labels}
    )
    return [item["name"] for item in (data or [])]


def list_repo_labels(repo: str) -> set:
    """Every label that already exists in the repo. Paginated at 100."""
    names: set = set()
    for page in range(1, 6):
        data, _, _ = _request(
            "GET", f"{API}/repos/{repo}/labels?per_page=100&page={page}"
        )
        if not data:
            break
        names |= {item["name"] for item in data}
        if len(data) < 100:
            break
    return names


def create_label(repo: str, name: str, color: str = "ededed",
                 description: str = "") -> None:
    if not os.environ.get("GITHUB_TOKEN"):
        raise GitHubError("GITHUB_TOKEN is required to create labels.")
    _request("POST", f"{API}/repos/{repo}/labels",
             body={"name": name, "color": color, "description": description[:100]})


def add_comment(repo: str, number: int, body: str) -> str:
    if not os.environ.get("GITHUB_TOKEN"):
        raise GitHubError("GITHUB_TOKEN is required to comment.")
    data, _, _ = _request("POST", f"{API}/repos/{repo}/issues/{number}/comments",
                          body={"body": body})
    return (data or {}).get("html_url", "")


def rate_remaining(headers: dict) -> str:
    return f"{headers.get('X-RateLimit-Remaining', '?')}/{headers.get('X-RateLimit-Limit', '?')}"
