from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime

from .config import load_config
from .models import JobPosting, SearchLink
from .sources import indeed_links, linkedin_links, scan_newgrad


BUCKETS = ("software", "product")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="autoapply")
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="Scan direct sources and print matched jobs")
    add_common_args(scan_parser)
    scan_parser.add_argument("--format", choices=("table", "json"), default="table")

    links_parser = subparsers.add_parser("links", help="Generate LinkedIn and Indeed review links")
    add_common_args(links_parser)
    links_parser.add_argument("--format", choices=("table", "json"), default="table")

    args = parser.parse_args(argv)
    config = load_config()
    buckets = BUCKETS if args.bucket == "all" else (args.bucket,)

    if args.command == "scan":
        jobs: list[JobPosting] = []
        for bucket in buckets:
            jobs.extend(scan_newgrad(config, bucket, args.hours))
        if args.format == "json":
            print_json([serialize_job(job) for job in jobs])
        else:
            print_jobs(jobs)
        return 0

    if args.command == "links":
        links: list[SearchLink] = []
        for bucket in buckets:
            links.extend(linkedin_links(config, bucket, args.hours))
            links.extend(indeed_links(config, bucket, args.hours))
        if args.format == "json":
            print_json([asdict(link) for link in links])
        else:
            print_links(links)
        return 0

    return 1


def add_common_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--bucket", choices=("all",) + BUCKETS, default="all")
    parser.add_argument("--hours", type=int, choices=range(1, 25), metavar="1-24", default=6)


def serialize_job(job: JobPosting) -> dict[str, object]:
    data = asdict(job)
    data["posted_at"] = job.posted_at.isoformat() if job.posted_at else None
    return data


def print_json(data: object) -> None:
    print(json.dumps(data, indent=2, default=str))


def print_jobs(jobs: list[JobPosting]) -> None:
    if not jobs:
        print("No direct-source jobs found in the requested time window.")
        return

    print(f"Found {len(jobs)} direct-source jobs")
    print()
    for index, job in enumerate(jobs, start=1):
        print(f"{index}. [{job.bucket}] {job.title} - {job.company}")
        print(f"   {job.location} | {job.work_model or 'work model unknown'} | {job.posted_label}")
        if job.salary:
            print(f"   Salary: {job.salary}")
        if job.h1b_sponsored:
            print(f"   H1B: {job.h1b_sponsored}")
        print(f"   {job.apply_url}")
        print()


def print_links(links: list[SearchLink]) -> None:
    for link in links:
        print(f"[{link.source}] [{link.bucket}] {link.query}")
        print(f"{link.url}")
        print(f"{link.note}")
        print()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

