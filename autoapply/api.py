from __future__ import annotations

from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query

from .db import list_jobs, list_scan_runs, ranked_job_to_dict, update_job_status
from .service import review_links, scan_bucket


Bucket = Literal["software", "product"]
Status = Literal["discovered", "saved", "rejected", "selected", "applied"]

app = FastAPI(
    title="Job Application Helper",
    description="Local-first job scanner and application review backend.",
    version="0.2.0",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/scan")
def scan(
    bucket: Bucket,
    hours: int = Query(default=6, ge=1, le=24),
    persist: bool = True,
) -> dict[str, object]:
    ranked = scan_bucket(bucket=bucket, hours=hours, persist=persist)
    return {
        "bucket": bucket,
        "hours": hours,
        "count": len(ranked),
        "jobs": [ranked_job_to_dict(item) for item in ranked],
    }


@app.get("/jobs")
def jobs(
    bucket: Optional[Bucket] = None,
    status: Optional[Status] = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, object]:
    rows = list_jobs(bucket=bucket, status=status, limit=limit)
    return {"count": len(rows), "jobs": rows}


@app.patch("/jobs/{job_id}/status")
def set_job_status(job_id: str, status: Status) -> dict[str, object]:
    updated = update_job_status(job_id, status)
    if not updated:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"id": job_id, "status": status}


@app.get("/links")
def links(
    bucket: Bucket,
    hours: int = Query(default=6, ge=1, le=24),
) -> dict[str, object]:
    items = review_links(bucket=bucket, hours=hours)
    return {"count": len(items), "links": [item.__dict__ for item in items]}


@app.get("/scan-runs")
def scan_runs(limit: int = Query(default=25, ge=1, le=100)) -> dict[str, object]:
    rows = list_scan_runs(limit=limit)
    return {"count": len(rows), "scan_runs": rows}
