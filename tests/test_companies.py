import pytest

from conftest import COMPANIES

pytestmark = pytest.mark.network


@pytest.mark.parametrize("company", COMPANIES, ids=lambda c: c.slug)
async def test_returns_jobs(company, jobs_cache):
	jobs = jobs_cache[company.slug]
	if isinstance(jobs, Exception):
		raise jobs
	assert isinstance(jobs, list)


@pytest.mark.parametrize("company", COMPANIES, ids=lambda c: c.slug)
async def test_job_fields_populated(company, jobs_cache):
	jobs = jobs_cache[company.slug]
	if isinstance(jobs, Exception):
		raise jobs
	for job in jobs:
		assert job.source == str(company.board)
		assert job.source_id
		assert job.title
		assert job.url
