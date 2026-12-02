from types import SimpleNamespace
from typing import Any, cast

import pytest
from github.PullRequest import PullRequest

from guard.config import Config
from guard.github_io import MARKER, collect_diff, upsert_comment
from guard.main import decide_outcome
from guard.models import Category, Finding, Outcome, Review, Severity
from guard.render import render_comment


def fake_pr(**attrs: Any) -> PullRequest:
    """A stand-in PullRequest; cast so the type checker accepts it."""
    return cast(PullRequest, SimpleNamespace(**attrs))


def make_cfg(**kw):
    base = dict(github_token="t", gemini_api_key="k", model="m", fail_on=Severity.HIGH,
                override_label="override", ignore_paths=("*.lock", "dist/*"), max_diff_chars=1000)
    return Config(**{**base, **kw})


def finding(sev):
    return Finding(severity=sev, category=Category.SECURITY, file="a.py", line=3,
                   title="t", explanation="e", suggestion="")


def test_outcomes():
    cfg = make_cfg()
    assert decide_outcome(Review(summary="s", findings=[]), cfg, set()) is Outcome.CLEAN
    low = Review(summary="s", findings=[finding(Severity.LOW)])
    assert decide_outcome(low, cfg, set()) is Outcome.PASSING
    high = Review(summary="s", findings=[finding(Severity.CRITICAL)])
    assert decide_outcome(high, cfg, set()) is Outcome.BLOCKED
    assert decide_outcome(high, cfg, {"override"}) is Outcome.OVERRIDDEN
    assert decide_outcome(high, make_cfg(fail_on=None), set()) is Outcome.PASSING


def test_config_from_env(monkeypatch):
    monkeypatch.setenv("INPUT_GEMINI-API-KEY", "abc")
    monkeypatch.setenv("INPUT_FAIL-ON", "none")
    monkeypatch.setenv("INPUT_IGNORE-PATHS", "a/*, b.lock")
    cfg = Config.from_env()
    assert cfg.gemini_api_key == "abc" and cfg.fail_on is None
    assert cfg.ignore_paths == ("a/*", "b.lock") and cfg.model == "gemini-2.5-flash"
    monkeypatch.setenv("INPUT_FAIL-ON", "bogus")
    with pytest.raises(ValueError):
        Config.from_env()


def test_collect_diff_filters_and_truncates():
    files = [
        SimpleNamespace(filename="src/a.py", status="modified", patch="@@ -1 +1 @@\n+x"),
        SimpleNamespace(filename="yarn.lock", status="modified", patch="+lock"),
        SimpleNamespace(filename="dist/app/b.js", status="added", patch="+js"),
        SimpleNamespace(filename="img.png", status="added", patch=None),
    ]
    pr = fake_pr(get_files=lambda: files)
    diff, truncated = collect_diff(pr, make_cfg())
    assert "src/a.py" in diff and "lock" not in diff and "dist" not in diff and not truncated
    big = [SimpleNamespace(filename="big.py", status="added", patch="+" * 5000)]
    diff, truncated = collect_diff(fake_pr(get_files=lambda: big), make_cfg())
    assert truncated and len(diff) == 1000


def test_render_contains_marker_and_findings():
    review = Review(summary="Risky.", findings=[finding(Severity.LOW), finding(Severity.CRITICAL)])
    body = render_comment(review, Outcome.BLOCKED, "abcdef123", make_cfg(), truncated=True)
    assert body.startswith(MARKER) and "CRITICAL" in body and "truncated" in body
    assert body.index("CRITICAL") < body.index("LOW")  # sorted by severity


def test_upsert_comment():
    calls = []
    existing = SimpleNamespace(body=f"{MARKER} old", edit=lambda b: calls.append(("edit", b)))
    pr = fake_pr(get_issue_comments=lambda: [SimpleNamespace(body="hi"), existing],
                 create_issue_comment=lambda b: calls.append(("create", b)))
    upsert_comment(pr, "new", create_if_missing=False)
    assert calls == [("edit", "new")]
    pr2 = fake_pr(get_issue_comments=lambda: [], create_issue_comment=lambda b: calls.append(("create", b)))
    upsert_comment(pr2, "x", create_if_missing=False)
    upsert_comment(pr2, "y", create_if_missing=True)
    assert calls[-1] == ("create", "y") and len(calls) == 2


def test_gemini_schema_accepts_models():
    from google.genai import types
    types.GenerateContentConfig(response_schema=Review, response_mime_type="application/json")


def test_footer_discloses_ai_and_links_feedback():
    review = Review(summary="s", findings=[])
    body = render_comment(review, Outcome.CLEAN, "abcdef123", make_cfg(), truncated=False)
    assert "AI-generated review" in body
    assert "`abcdef1`" in body  # short commit sha
    assert "https://github.com/Seedname/Ethics-Project/issues" in body
