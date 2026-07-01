from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class JobPosting:
    id: str
    source: str
    bucket: str
    title: str
    company: str
    location: str
    apply_url: str
    posted_at: datetime | None = None
    salary: str | None = None
    work_model: str | None = None
    h1b_sponsored: str | None = None
    qualifications: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def posted_label(self) -> str:
        if not self.posted_at:
            return "unknown"
        return self.posted_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


@dataclass(frozen=True)
class SearchLink:
    source: str
    bucket: str
    query: str
    url: str
    note: str


@dataclass(frozen=True)
class RankedJob:
    job: JobPosting
    score: int
    reasons: list[str]
    warnings: list[str]

