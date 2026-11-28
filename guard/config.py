import os
from dataclasses import dataclass

from guard.models import Severity


def _input(name: str, default: str = "") -> str:
    # GitHub exposes action inputs as INPUT_<NAME>; hyphens are kept as-is.
    return os.environ.get(f"INPUT_{name.upper()}", "").strip() or default


def _parse_threshold(value: str) -> Severity | None:
    value = value.lower()
    if value == "none":
        return None
    try:
        return Severity(value)
    except ValueError:
        raise ValueError(f"fail-on must be one of low, medium, high, critical, none (got {value!r})")


@dataclass(frozen=True)
class Config:
    github_token: str
    gemini_api_key: str
    model: str
    fail_on: Severity | None
    override_label: str
    ignore_paths: tuple[str, ...]
    max_diff_chars: int

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            github_token=_input("github-token"),
            gemini_api_key=_input("gemini-api-key"),
            model=_input("model", "gemini-2.5-flash"),
            fail_on=_parse_threshold(_input("fail-on", "high")),
            override_label=_input("override-label", "ai-guard-override"),
            ignore_paths=tuple(p.strip() for p in _input("ignore-paths").split(",") if p.strip()),
            max_diff_chars=int(_input("max-diff-chars", "60000")),
        )
