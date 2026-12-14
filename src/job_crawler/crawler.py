from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

import aiohttp

from job_crawler.core.company import Company, get_companies

if TYPE_CHECKING:
	from collections.abc import Iterable

	from job_crawler.core.job import Job

logger = logging.getLogger(__name__)


async def crawl(
	companies: Iterable[Company] | None = None,
	timeout: int = 30,
	max_connections_per_host: int = 10,
) -> dict[str, list[Job]]:
	"""Crawl every company's board and return its jobs, keyed by company slug.

	At most ``max_connections_per_host`` requests run at once against any one
	host; further requests wait for a free connection. ``timeout`` applies to
	connecting and to each read, not to that wait, so a long queue does not
	cause timeouts. Companies whose board fails are logged and left out of the
	result.
	"""
	if companies is None:
		companies = get_companies().values()
	companies = list(companies)
	client_timeout = aiohttp.ClientTimeout(sock_connect=timeout, sock_read=timeout)
	connector = aiohttp.TCPConnector(limit_per_host=max_connections_per_host)
	async with aiohttp.ClientSession(timeout=client_timeout, connector=connector) as session:
		results = await asyncio.gather(*(c.board.fetch_jobs(session) for c in companies), return_exceptions=True)

	jobs: dict[str, list[Job]] = {}
	for company, result in zip(companies, results, strict=True):
		if isinstance(result, BaseException):
			logger.warning("Crawling %s (%s) failed: %s", company.slug, company.board, result)
			continue
		jobs[company.slug] = result
	return jobs
