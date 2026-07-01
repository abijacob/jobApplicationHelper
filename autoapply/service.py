from __future__ import annotations

from .config import load_config
from .db import complete_scan_run, create_scan_run, upsert_ranked_jobs
from .models import RankedJob, SearchLink
from .scoring import rank_jobs
from .sources import indeed_links, linkedin_links, scan_newgrad


def scan_bucket(bucket: str, hours: int, persist: bool = True) -> list[RankedJob]:
    config = load_config()
    run_id = create_scan_run(bucket, hours) if persist else None
    try:
        jobs = scan_newgrad(config, bucket, hours)
        ranked = rank_jobs(jobs)
        if persist:
            upsert_ranked_jobs(ranked)
            complete_scan_run(run_id or 0, len(ranked))
        return ranked
    except Exception as exc:
        if persist and run_id:
            complete_scan_run(run_id, 0, str(exc))
        raise


def review_links(bucket: str, hours: int) -> list[SearchLink]:
    config = load_config()
    return linkedin_links(config, bucket, hours) + indeed_links(config, bucket, hours)

