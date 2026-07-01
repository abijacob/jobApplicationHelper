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

## Buckets

- `software`: SWE, frontend, AI/ML, software engineer.
- `product`: product management, project manager, business analyst.

Source configuration lives in `config/sources.json`.

