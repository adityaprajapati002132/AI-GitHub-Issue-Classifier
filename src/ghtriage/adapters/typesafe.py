"""The Jev client, constructed in one place.

Every entrypoint wants the same thing: a client, or a clear error explaining
which variable is missing. Keeping that here means the CLI, the Action and the
eval harness cannot drift apart on defaults.
"""

from __future__ import annotations

from ghtriage import settings

DEFAULT_MODEL = "jev-latest"
DEFAULT_TIMEOUT = 10.0


class MissingKey(RuntimeError):
    pass


def build_client(model: str = DEFAULT_MODEL, timeout: float = DEFAULT_TIMEOUT):
    """A synchronous TypeSafeClient, or MissingKey with instructions."""
    try:
        from typesafe_sdk import TypeSafeClient
    except ImportError as exc:  # pragma: no cover
        raise MissingKey(
            "typesafe-sdk is not installed. Run: pip install -e ."
        ) from exc

    if not settings.api_key():
        raise MissingKey(
            "TYPESAFE_API_KEY is not set.\n"
            "  Put it in .env (copy .env.example) or export it in your shell.\n"
            "  Keys: https://console.typesafe.ai"
        )

    return TypeSafeClient(model=model, timeout=timeout)
