import sys

from guard.config import Config
from guard.github_io import collect_diff, load_pull_request, upsert_comment
from guard.models import Outcome, Review
from guard.render import render_comment
from guard.reviewer import review_diff


def annotate(level: str, message: str, **props: str | int) -> None:
    """Emit a GitHub Actions workflow command (shows up as an annotation)."""
    esc = lambda s: str(s).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    esc_prop = lambda s: esc(s).replace(":", "%3A").replace(",", "%2C")
    prop_str = ",".join(f"{k}={esc_prop(v)}" for k, v in props.items() if v)
    print(f"::{level}{' ' + prop_str if prop_str else ''}::{esc(message)}")


def decide_outcome(review: Review, cfg: Config, labels: set[str]) -> Outcome:
    if not review.findings:
        return Outcome.CLEAN
    if not review.has_blocking(cfg.fail_on):
        return Outcome.PASSING
    return Outcome.OVERRIDDEN if cfg.override_label in labels else Outcome.BLOCKED


def run() -> int:
    cfg = Config.from_env()
    if not cfg.gemini_api_key:
        annotate("warning", "No Gemini API key available (fork PR or missing secret). Skipping review.")
        return 0

    pr = load_pull_request(cfg)
    diff, truncated = collect_diff(pr, cfg)
    if not diff.strip():
        print("No reviewable changes after filtering.")
        return 0

    try:
        review = review_diff(diff, cfg)
    except Exception as e:  # fail open: a Gemini outage shouldn't block every merge
        annotate("warning", f"AI review failed, skipping: {e}")
        return 0

    outcome = decide_outcome(review, cfg, {label.name for label in pr.labels})
    body = render_comment(review, outcome, pr.head.sha, cfg, truncated)
    upsert_comment(pr, body, create_if_missing=bool(review.findings))

    for f in review.findings:
        level = "error" if f.severity.rank >= 2 else "warning"
        annotate(level, f.explanation, file=f.file, line=f.line, title=f.title)

    return 1 if outcome is Outcome.BLOCKED else 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Exception as e:
        annotate("error", str(e))
        sys.exit(1)
