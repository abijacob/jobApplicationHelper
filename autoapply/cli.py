from __future__ import annotations

import argparse
import json
import sys

from .db import init_db, list_jobs, ranked_job_to_dict, update_job_status
from .config import load_config
from .models import SearchLink
from .service import scan_bucket
from .sources import indeed_links, linkedin_links


BUCKETS = ("software", "product")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="autoapply")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="Scan direct sources and print matched jobs")
    add_common_args(scan_parser)
    scan_parser.add_argument("--format", choices=("table", "json"), default="table")
    scan_parser.add_argument("--no-save", action="store_true", help="Do not persist scan results to SQLite")

    links_parser = subparsers.add_parser("links", help="Generate LinkedIn and Indeed review links")
    add_common_args(links_parser)
    links_parser.add_argument("--format", choices=("table", "json"), default="table")

    jobs_parser = subparsers.add_parser("jobs", help="List persisted jobs from SQLite")
    jobs_parser.add_argument("--bucket", choices=("all",) + BUCKETS, default="all")
    jobs_parser.add_argument("--status", choices=("discovered", "saved", "rejected", "selected", "applied"))
    jobs_parser.add_argument("--limit", type=int, default=50)
    jobs_parser.add_argument("--format", choices=("table", "json"), default="table")

    status_parser = subparsers.add_parser("status", help="Update a persisted job status")
    status_parser.add_argument("job_id")
    status_parser.add_argument("status", choices=("discovered", "saved", "rejected", "selected", "applied"))

    args = parser.parse_args(argv)
    config = load_config()

    if args.command == "scan":
        buckets = BUCKETS if args.bucket == "all" else (args.bucket,)
        ranked_jobs = []
        for bucket in buckets:
            ranked_jobs.extend(scan_bucket(bucket, args.hours, persist=not args.no_save))
        if args.format == "json":
            print_json([ranked_job_to_dict(item) for item in ranked_jobs])
        else:
            print_ranked_jobs(ranked_jobs)
        return 0

    if args.command == "links":
        buckets = BUCKETS if args.bucket == "all" else (args.bucket,)
        links: list[SearchLink] = []
        for bucket in buckets:
            links.extend(linkedin_links(config, bucket, args.hours))
            links.extend(indeed_links(config, bucket, args.hours))
        if args.format == "json":
            print_json([link.__dict__ for link in links])
        else:
            print_links(links)
        return 0

    if args.command == "jobs":
        init_db()
        rows = list_jobs(
            bucket=None if args.bucket == "all" else args.bucket,
            status=args.status,
            limit=args.limit,
        )
        if args.format == "json":
            print_json(rows)
        else:
            print_persisted_jobs(rows)
        return 0

    if args.command == "status":
        updated = update_job_status(args.job_id, args.status)
        if not updated:
            print(f"Job not found: {args.job_id}", file=sys.stderr)
            return 1
        print(f"Updated {args.job_id} -> {args.status}")
        return 0

    return 1


def add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--bucket", choices=("all",) + BUCKETS, default="all")
    parser.add_argument("--hours", type=int, choices=range(1, 25), metavar="1-24", default=6)


def print_json(data: object) -> None:
    print(json.dumps(data, indent=2, default=str))


def print_ranked_jobs(ranked_jobs) -> None:
    if not ranked_jobs:
        print("No direct-source jobs found in the requested time window.")
        return

    print(f"Found {len(ranked_jobs)} direct-source jobs")
    print()
    for index, ranked in enumerate(ranked_jobs, start=1):
        job = ranked.job
        print(f"{index}. [{job.bucket}] {job.title} - {job.company}")
        print(f"   Score {ranked.score} | {job.location} | {job.work_model or 'work model unknown'} | {job.posted_label}")
        if job.salary:
            print(f"   Salary: {job.salary}")
        if job.h1b_sponsored:
            print(f"   H1B: {job.h1b_sponsored}")
        if ranked.reasons:
            print(f"   Reasons: {', '.join(ranked.reasons[:3])}")
        if ranked.warnings:
            print(f"   Warnings: {', '.join(ranked.warnings[:3])}")
        print(f"   {job.apply_url}")
        print()


def print_persisted_jobs(jobs: list[dict[str, object]]) -> None:
    if not jobs:
        print("No persisted jobs found.")
        return

    print(f"Found {len(jobs)} persisted jobs")
    print()
    for index, job in enumerate(jobs, start=1):
        print(f"{index}. [{job['bucket']}] [{job['status']}] {job['title']} - {job['company']}")
        print(f"   Score {job['score']} | {job['location']} | {job.get('work_model') or 'work model unknown'} | {job.get('posted_at') or 'unknown'}")
        print(f"   ID: {job['id']}")
        print(f"   {job['apply_url']}")
        print()


def print_links(links: list[SearchLink]) -> None:
    for link in links:
        print(f"[{link.source}] [{link.bucket}] {link.query}")
        print(f"{link.url}")
        print(f"{link.note}")
        print()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
