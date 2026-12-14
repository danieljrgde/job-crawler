import asyncio

import aiohttp
import pytest

from job_crawler import get_companies

COMPANIES = list(get_companies().values())


@pytest.fixture(scope="session")
async def jobs_cache():
	connector = aiohttp.TCPConnector(limit_per_host=10)
	async with aiohttp.ClientSession(connector=connector) as session:
		results = await asyncio.gather(
			*[company.board.fetch_jobs(session) for company in COMPANIES],
			return_exceptions=True,
		)
	return {company.slug: result for company, result in zip(COMPANIES, results, strict=True)}
