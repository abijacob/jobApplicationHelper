from __future__ import annotations

import html
import json
import re
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .models import JobPosting, SearchLink


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
)


class NextDataParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._capturing = False
        self.data = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "script" and attr_map.get("id") == "__NEXT_DATA__":
            self._capturing = True

    def handle_data(self, data: str) -> None:
        if self._capturing:
            self.data += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._capturing:
            self._capturing = False


def fetch_text(url: str, timeout: int = 30) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        body = response.read()
    return body.decode("utf-8", errors="replace")


def extract_next_data(page: str) -> dict[str, Any]:
    parser = NextDataParser()
    parser.feed(page)
    if not parser.data:
        raise ValueError("Could not find __NEXT_DATA__ in the page")
    return json.loads(html.unescape(parser.data))


def parse_jobright_time(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        timestamp = int(value)
    except (TypeError, ValueError):
        return None
    if timestamp > 10_000_000_000:
        timestamp = timestamp // 1000
    return datetime.fromtimestamp(timestamp, tz=timezone.utc)


def within_hours(posted_at: datetime | None, hours: int, now: datetime) -> bool:
    if not posted_at:
        return False
    lower_bound = now - timedelta(hours=hours)
    future_tolerance = now + timedelta(hours=24)
    return lower_bound <= posted_at <= future_tolerance


def scan_newgrad(config: dict[str, Any], bucket: str, hours: int) -> list[JobPosting]:
    source_config = config["newgrad"]
    now = datetime.now(timezone.utc)
    jobs: list[JobPosting] = []

    for category in source_config["buckets"][bucket]:
        url = source_config["base_url"].format(
            country=source_config.get("country", "us"),
            category=category,
        )
        page = fetch_text(url)
        data = extract_next_data(page)
        page_props = data.get("props", {}).get("pageProps", {})
        for item in page_props.get("initialJobs", []):
            posted_at = parse_jobright_time(item.get("postedDate"))
            if not within_hours(posted_at, hours, now):
                continue
            jobs.append(
                JobPosting(
                    id=str(item.get("id", "")),
                    source=f"newgrad:{category}",
                    bucket=bucket,
                    title=str(item.get("title") or ""),
                    company=str(item.get("company") or ""),
                    location=str(item.get("location") or ""),
                    salary=item.get("salary"),
                    posted_at=posted_at,
                    apply_url=str(item.get("applyUrl") or ""),
                    work_model=item.get("workModel"),
                    h1b_sponsored=item.get("h1bSponsored"),
                    qualifications=item.get("qualifications"),
                    raw=item,
                )
            )

    return dedupe_jobs(jobs)


def dedupe_jobs(jobs: list[JobPosting]) -> list[JobPosting]:
    seen: set[str] = set()
    unique: list[JobPosting] = []
    for job in sorted(jobs, key=lambda item: item.posted_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True):
        key = job.id or re.sub(r"\W+", "", f"{job.company}:{job.title}:{job.location}".lower())
        if key in seen:
            continue
        seen.add(key)
        unique.append(job)
    return unique


def linkedin_links(config: dict[str, Any], bucket: str, hours: int) -> list[SearchLink]:
    source_config = config["linkedin"]
    seconds = max(3600, hours * 3600)
    links: list[SearchLink] = []
    for query in source_config["buckets"][bucket]:
        params = {
            "keywords": query,
            "location": source_config.get("location", "United States"),
            "f_TPR": f"r{seconds}",
            "sortBy": "DD",
        }
        links.append(
            SearchLink(
                source="linkedin",
                bucket=bucket,
                query=query,
                url=f"{source_config['base_url']}?{urlencode(params)}",
                note="Review in browser. LinkedIn direct scraping is intentionally not automated.",
            )
        )
    return links


def indeed_links(config: dict[str, Any], bucket: str, hours: int) -> list[SearchLink]:
    source_config = config["indeed"]
    links: list[SearchLink] = []
    for query in source_config["buckets"][bucket]:
        params = {
            "q": query,
            "l": source_config.get("location", "United States"),
            "fromage": "1",
            "sort": "date",
        }
        links.append(
            SearchLink(
                source="indeed",
                bucket=bucket,
                query=query,
                url=f"{source_config['base_url']}?{urlencode(params)}",
                note=f"Indeed public filter is day-granular; use this as a freshest-first review link for the last {hours} hours.",
            )
        )
    return links

