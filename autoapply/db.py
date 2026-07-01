from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import ROOT
from .models import JobPosting, RankedJob


DEFAULT_DB = ROOT / "data" / "autoapply.sqlite3"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect(db_path: Path = DEFAULT_DB) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    return connection


def init_db(db_path: Path = DEFAULT_DB) -> None:
    with connect(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS scan_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bucket TEXT NOT NULL,
                hours INTEGER NOT NULL,
                started_at TEXT NOT NULL,
                completed_at TEXT,
                jobs_found INTEGER DEFAULT 0,
                error TEXT
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                bucket TEXT NOT NULL,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT NOT NULL,
                apply_url TEXT NOT NULL,
                posted_at TEXT,
                salary TEXT,
                work_model TEXT,
                h1b_sponsored TEXT,
                qualifications TEXT,
                score INTEGER NOT NULL DEFAULT 0,
                score_reasons TEXT NOT NULL DEFAULT '[]',
                score_warnings TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'discovered',
                raw_json TEXT NOT NULL DEFAULT '{}',
                first_seen_at TEXT NOT NULL,
                last_seen_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_jobs_bucket_status ON jobs(bucket, status);
            CREATE INDEX IF NOT EXISTS idx_jobs_posted_at ON jobs(posted_at);
            CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(score);
            """
        )


def create_scan_run(bucket: str, hours: int, db_path: Path = DEFAULT_DB) -> int:
    init_db(db_path)
    with connect(db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO scan_runs (bucket, hours, started_at) VALUES (?, ?, ?)",
            (bucket, hours, utc_now()),
        )
        return int(cursor.lastrowid)


def complete_scan_run(
    run_id: int,
    jobs_found: int,
    error: str | None = None,
    db_path: Path = DEFAULT_DB,
) -> None:
    with connect(db_path) as connection:
        connection.execute(
            """
            UPDATE scan_runs
            SET completed_at = ?, jobs_found = ?, error = ?
            WHERE id = ?
            """,
            (utc_now(), jobs_found, error, run_id),
        )


def upsert_ranked_jobs(ranked_jobs: list[RankedJob], db_path: Path = DEFAULT_DB) -> None:
    init_db(db_path)
    now = utc_now()
    with connect(db_path) as connection:
        for ranked in ranked_jobs:
            job = ranked.job
            existing = connection.execute("SELECT id FROM jobs WHERE id = ?", (job.id,)).fetchone()
            first_seen = now if existing is None else None
            payload = (
                job.id,
                job.source,
                job.bucket,
                job.title,
                job.company,
                job.location,
                job.apply_url,
                job.posted_at.isoformat() if job.posted_at else None,
                job.salary,
                job.work_model,
                job.h1b_sponsored,
                job.qualifications,
                ranked.score,
                json.dumps(ranked.reasons),
                json.dumps(ranked.warnings),
                json.dumps(job.raw),
                first_seen,
                now,
            )
            connection.execute(
                """
                INSERT INTO jobs (
                    id, source, bucket, title, company, location, apply_url,
                    posted_at, salary, work_model, h1b_sponsored, qualifications,
                    score, score_reasons, score_warnings, raw_json, first_seen_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    source = excluded.source,
                    bucket = excluded.bucket,
                    title = excluded.title,
                    company = excluded.company,
                    location = excluded.location,
                    apply_url = excluded.apply_url,
                    posted_at = excluded.posted_at,
                    salary = excluded.salary,
                    work_model = excluded.work_model,
                    h1b_sponsored = excluded.h1b_sponsored,
                    qualifications = excluded.qualifications,
                    score = excluded.score,
                    score_reasons = excluded.score_reasons,
                    score_warnings = excluded.score_warnings,
                    raw_json = excluded.raw_json,
                    last_seen_at = excluded.last_seen_at
                """,
                payload,
            )


def list_jobs(
    bucket: str | None = None,
    status: str | None = None,
    limit: int = 100,
    db_path: Path = DEFAULT_DB,
) -> list[dict[str, Any]]:
    init_db(db_path)
    clauses: list[str] = []
    params: list[Any] = []
    if bucket:
        clauses.append("bucket = ?")
        params.append(bucket)
    if status:
        clauses.append("status = ?")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    with connect(db_path) as connection:
        rows = connection.execute(
            f"""
            SELECT * FROM jobs
            {where}
            ORDER BY score DESC, posted_at DESC
            LIMIT ?
            """,
            params,
        ).fetchall()
    return [row_to_dict(row) for row in rows]


def update_job_status(job_id: str, status: str, db_path: Path = DEFAULT_DB) -> bool:
    init_db(db_path)
    with connect(db_path) as connection:
        cursor = connection.execute(
            "UPDATE jobs SET status = ? WHERE id = ?",
            (status, job_id),
        )
        return cursor.rowcount > 0


def list_scan_runs(limit: int = 25, db_path: Path = DEFAULT_DB) -> list[dict[str, Any]]:
    init_db(db_path)
    with connect(db_path) as connection:
        rows = connection.execute(
            """
            SELECT * FROM scan_runs
            ORDER BY started_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["score_reasons"] = json.loads(data["score_reasons"] or "[]")
    data["score_warnings"] = json.loads(data["score_warnings"] or "[]")
    data["raw_json"] = json.loads(data["raw_json"] or "{}")
    return data


def ranked_job_to_dict(ranked: RankedJob) -> dict[str, Any]:
    data = asdict(ranked.job)
    data["posted_at"] = ranked.job.posted_at.isoformat() if ranked.job.posted_at else None
    data["score"] = ranked.score
    data["score_reasons"] = ranked.reasons
    data["score_warnings"] = ranked.warnings
    return data

