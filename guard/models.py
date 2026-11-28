from enum import Enum

from pydantic import BaseModel, Field


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def rank(self) -> int:
        return list(Severity).index(self)


class Category(str, Enum):
    SECURITY = "security"
    AI_ANTIPATTERN = "ai-antipattern"
    BUG = "bug"


# These two models double as the structured-output schema sent to Gemini.
# (No default values: the Gemini schema works best with every field required.)
class Finding(BaseModel):
    severity: Severity
    category: Category
    file: str
    line: int = Field(description="Line number in the new version of the file, or 0 if unknown")
    title: str = Field(description="Short one-line title")
    explanation: str = Field(description="What is wrong and why it matters")
    suggestion: str = Field(description="How to fix it, or an empty string")


class Review(BaseModel):
    summary: str = Field(description="One or two sentence overview of the change's risk")
    findings: list[Finding]

    def sorted_findings(self) -> list[Finding]:
        return sorted(self.findings, key=lambda f: f.severity.rank, reverse=True)

    def has_blocking(self, threshold: Severity | None) -> bool:
        return threshold is not None and any(f.severity.rank >= threshold.rank for f in self.findings)


class Outcome(str, Enum):
    CLEAN = "clean"            # nothing found
    PASSING = "passing"        # findings, but below the blocking threshold
    BLOCKED = "blocked"        # findings at/above threshold -> check fails
    OVERRIDDEN = "overridden"  # blocking findings, but the override label is set
