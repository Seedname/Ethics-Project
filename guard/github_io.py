import json
import os
from fnmatch import fnmatch

from github import Auth, Github
from github.PullRequest import PullRequest

from guard.config import Config

MARKER = "<!-- ai-pr-guard -->"


def load_pull_request(cfg: Config) -> PullRequest:
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        event = json.load(f)
    if "pull_request" not in event:
        raise RuntimeError("This action must run on a pull_request event.")
    repo = Github(auth=Auth.Token(cfg.github_token)).get_repo(os.environ["GITHUB_REPOSITORY"])
    return repo.get_pull(event["pull_request"]["number"])


def collect_diff(pr: PullRequest, cfg: Config) -> tuple[str, bool]:
    """Return (diff text, was_truncated). Skips ignored paths and binary files."""
    parts: list[str] = []
    size = 0
    for f in pr.get_files():
        if not f.patch or any(fnmatch(f.filename, glob) for glob in cfg.ignore_paths):
            continue
        part = f"### File: {f.filename} ({f.status})\n{f.patch}\n"
        parts.append(part)
        size += len(part)
        if size > cfg.max_diff_chars:
            break
    diff = "\n".join(parts)
    return diff[: cfg.max_diff_chars], size > cfg.max_diff_chars


def upsert_comment(pr: PullRequest, body: str, *, create_if_missing: bool) -> None:
    """Edit our existing comment in place, or create it (only if there is something to say)."""
    existing = next((c for c in pr.get_issue_comments() if MARKER in c.body), None)
    if existing:
        existing.edit(body)
    elif create_if_missing:
        pr.create_issue_comment(body)
