from __future__ import annotations

from datetime import datetime, timezone

from .models import JobPosting, RankedJob


SOFTWARE_POSITIVE = (
    "software engineer",
    "software developer",
    "frontend",
    "front end",
    "full stack",
    "backend",
    "developer",
    "ai engineer",
    "machine learning",
    "ml engineer",
    "data engineer",
    "qa automation",
    "new grad",
    "associate",
    "junior",
    "entry",
)

PRODUCT_POSITIVE = (
    "product manager",
    "associate product manager",
    "product analyst",
    "product owner",
    "project manager",
    "project coordinator",
    "business analyst",
    "business systems analyst",
    "program coordinator",
    "operations analyst",
    "associate",
    "junior",
    "entry",
)

SENIORITY_NEGATIVE = (
    "senior",
    "sr.",
    "staff",
    "principal",
    "lead",
    "director",
    "executive",
    "manager ii",
    "manager iii",
)

LOW_SIGNAL_PRODUCT = (
    "construction",
    "roofing",
    "field engineer",
    "youth development",
)


def rank_jobs(jobs: list[JobPosting]) -> list[RankedJob]:
    ranked = [score_job(job) for job in jobs]
    return sorted(ranked, key=lambda item: item.score, reverse=True)


def score_job(job: JobPosting) -> RankedJob:
    text = " ".join(
        value
        for value in (
            job.title,
            job.company,
            job.location,
            job.work_model or "",
            job.salary or "",
            job.h1b_sponsored or "",
            job.qualifications or "",
        )
        if value
    ).lower()

    score = 40
    reasons: list[str] = []
    warnings: list[str] = []

    positive_terms = SOFTWARE_POSITIVE if job.bucket == "software" else PRODUCT_POSITIVE
    for term in positive_terms:
        if term in text:
            score += 8
            reasons.append(f"Matches '{term}'")

    if job.posted_at:
        age_hours = (datetime.now(timezone.utc) - job.posted_at).total_seconds() / 3600
        if age_hours <= 3:
            score += 20
            reasons.append("Posted in the last 3 hours")
        elif age_hours <= 6:
            score += 12
            reasons.append("Posted in the last 6 hours")
        elif age_hours <= 24:
            score += 5
            reasons.append("Posted in the last 24 hours")

    if "remote" in (job.work_model or "").lower() or "remote" in job.location.lower():
        score += 5
        reasons.append("Remote-friendly")

    for term in SENIORITY_NEGATIVE:
        if term in text:
            score -= 15
            warnings.append(f"May be too senior: '{term}'")

    if "unpaid" in text:
        score -= 25
        warnings.append("Unpaid role")

    if "u.s. citizenship is required" in text or "us citizenship is required" in text:
        score -= 25
        warnings.append("Requires U.S. citizenship")

    if job.h1b_sponsored == "No":
        warnings.append("Marked as no H1B sponsorship")

    if job.bucket == "product":
        for term in LOW_SIGNAL_PRODUCT:
            if term in text:
                score -= 10
                warnings.append(f"May be less relevant product work: '{term}'")

    if not reasons:
        warnings.append("Low keyword overlap with target bucket")

    return RankedJob(job=job, score=max(0, min(score, 100)), reasons=dedupe(reasons), warnings=dedupe(warnings))


def dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        unique.append(value)
    return unique

