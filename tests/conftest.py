import asyncio

import aiohttp
import pytest

from job_crawler import get_companies

COMPANIES = list(get_companies().values())


@pytest.fixture(scope="session")
def event_loop():
	loop = asyncio.new_event_loop()
	yield loop
	loop.close()


@pytest.fixture(scope="session")
async def jobs_cache():
	async with aiohttp.ClientSession() as session:
		results = await asyncio.gather(
			*[company.board.fetch_jobs(session) for company in COMPANIES],
			return_exceptions=True,
		)
	return {company.slug: result for company, result in zip(COMPANIES, results, strict=False)}
