# job-crawler

Crawls job postings from company career pages and returns them as structured `Job` objects. Currently supports companies using [Ashby](https://www.ashbyhq.com/), [Greenhouse](https://www.greenhouse.com/), [Lever](https://www.lever.co/), [SmartRecruiters](https://www.smartrecruiters.com/), [Workable](https://www.workable.com/) and [Workday](https://www.workday.com/) job boards.

## Setup

Requires Python 3.13+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --group dev
```

## Usage

```python
import asyncio
from job_crawler import crawl

jobs = asyncio.run(crawl())  # {company slug: [Job, ...]}
for slug, company_jobs in jobs.items():
    for job in company_jobs:
        print(slug, job)
```

Companies whose board fails are logged and left out of the result.

You can also pass a subset of companies, looked up by slug:

```python
import asyncio
from job_crawler import crawl, get_companies

companies = get_companies()
jobs = asyncio.run(crawl([companies["adyen"], companies["stripe"]]))
```

## Running tests

```bash
pytest tests/             # offline tests only
pytest tests/ -m network  # live tests against every company's board
```

## Contributing

### Adding a new company

**1. Check which job board the company uses.**

Look at the company's careers page URL. Supported boards:

| Board | URL pattern |
|---|---|
| Ashby | `jobs.ashbyhq.com/<slug>` |
| Greenhouse | `boards.greenhouse.io/<token>` |
| Lever | `jobs.lever.co/<slug>` |
| SmartRecruiters | `jobs.smartrecruiters.com/<slug>` |
| Workable | `apply.workable.com/<slug>` |
| Workday | `<company>.wd<n>.myworkdayjobs.com` |

**2. If the board is not yet supported, create it.**

Add a new file under [src/job_crawler/boards/](src/job_crawler/boards/) with a subclass of `Board` from [src/job_crawler/core/board.py](src/job_crawler/core/board.py). Give it an `ats: Literal["<name>"] = "<name>"` field plus its settings as fields, and implement `__str__` (a short label for logs, also used as each job's `source`), `_fetch_postings` and `_to_job`. Then import it in [src/job_crawler/boards/\_\_init\_\_.py](src/job_crawler/boards/__init__.py) and add it to the `AnyBoard` union there.

**3. Add a TOML file for the company: `src/job_crawler/data/companies/<company-slug>.toml`.**

The file name is the company's slug, in lowercase kebab-case (e.g. `acme-corp.toml`).

```toml
name = "Acme Corp"
website = "https://acme.com/"
gics = "application-software"

[board]
ats = "greenhouse"
board_token = "acmecorp"
```

- `gics` is the company's [GICS®](https://www.msci.com/our-solutions/indexes/gics) sub-industry, given by its key in [src/job_crawler/data/gics.toml](src/job_crawler/data/gics.toml). The sector, industry group and industry are filled in from that table. To find a company's sub-industry, look it up on MSCI's GICS search or on its profile on Bloomberg, Reuters or Yahoo Finance.
- `[board]` holds the board's settings: `ats` picks the board (the applicant tracking system hosting it), and the other keys are that board's fields. For Greenhouse, `board_token` is the slug in `boards.greenhouse.io/<board_token>`. For Ashby, Lever, SmartRecruiters and Workable, `slug` is the slug in `jobs.ashbyhq.com/<slug>`, `jobs.lever.co/<slug>`, `jobs.smartrecruiters.com/<slug>` or `apply.workable.com/<slug>`. For Workday, use `tenant`, `instance` and `site` from `https://<tenant>.<instance>.myworkdayjobs.com/<site>`.

Files are checked when they load: a missing or unknown key, an unknown GICS key or a bad slug raises an error naming the file.

That's it — no new Python file, no new test file. The parameterized test suite in [tests/test_companies.py](tests/test_companies.py) picks up the new entry automatically.
