# Auto Apply App Jobs

Local job discovery and review workflow for fresh postings.

This first slice focuses on safe collection:

- New Grad Jobs / Jobright listings are scanned directly from their public Next.js data.
- LinkedIn search URLs are generated with the hourly `f_TPR` filter for review in your browser.
- Indeed search URLs are generated with date sorting and the shortest public date filter available.

LinkedIn and Indeed are intentionally not silently scraped here. Use the generated links to review results in your browser, then add selected application URLs to the later autofill queue.

## Quick Start

```bash
python3 -m autoapply.cli scan --hours 6
python3 -m autoapply.cli scan --bucket software --hours 3 --format json
python3 -m autoapply.cli links --hours 1
```

Scans are saved to a local SQLite database at `data/autoapply.sqlite3` by default.

```bash
python3 -m autoapply.cli jobs --bucket software
python3 -m autoapply.cli status <job_id> saved
```

## Local Backend

Install the free local dependencies:

```bash
python3 -m pip install -r requirements.txt
```

Run the FastAPI backend:

```bash
python3 -m uvicorn autoapply.api:app --reload
```

Useful local endpoints:

- `GET /health`
- `POST /scan?bucket=software&hours=6`
- `POST /scan?bucket=product&hours=6`
- `GET /jobs?bucket=software`
- `PATCH /jobs/{job_id}/status?status=saved`
- `GET /links?bucket=software&hours=3`
- `GET /scan-runs`

## Buckets

- `software`: SWE, frontend, AI/ML, software engineer.
- `product`: product management, project manager, business analyst.

Source configuration lives in `config/sources.json`.

## Cost Controls

The MVP is local-first and avoids paid services:

- SQLite instead of paid databases.
- Rule-based scoring instead of paid AI calls.
- Local files instead of cloud storage.
- LinkedIn and Indeed are review-link sources, not silent scrapers.
