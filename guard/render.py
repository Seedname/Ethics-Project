from guard.config import Config
from guard.github_io import MARKER
from guard.models import Outcome, Review

ICONS = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵"}


def _status_line(outcome: Outcome, cfg: Config) -> str:
    return {
        Outcome.BLOCKED: (
            f"⛔ **Blocking:** findings at or above `{cfg.fail_on and cfg.fail_on.value}` severity. "
            f"Fix them, or a maintainer can add the `{cfg.override_label}` label to override."
        ),
        Outcome.OVERRIDDEN: f"⚠️ Blocking findings present, but **overridden** via the `{cfg.override_label}` label.",
        Outcome.PASSING: "⚠️ Findings are below the blocking threshold, so this check passes.",
        Outcome.CLEAN: "✅ No issues found.",
    }[outcome]


def render_comment(review: Review, outcome: Outcome, sha: str, cfg: Config, truncated: bool) -> str:
    lines = [MARKER, "## 🛡️ AI PR Guard", "", _status_line(outcome, cfg), "", review.summary, ""]

    for f in review.sorted_findings():
        location = f"{f.file}:{f.line}" if f.line else f.file
        lines += [
            f"### {ICONS[f.severity.value]} {f.severity.value.upper()} · {f.category.value} · {f.title}",
            f"`{location}`",
            "",
            f.explanation,
        ]
        if f.suggestion:
            lines += ["", f"**Suggested fix:** {f.suggestion}"]
        lines.append("")

    if truncated:
        lines.append("> ℹ️ The diff was large and was truncated; some changes were not reviewed.\n")
    lines.append(f"<sub>Commit `{sha[:7]}` · model `{cfg.model}` · AI review can be wrong, so verify before acting.</sub>")
    return "\n".join(lines)[:65000]
