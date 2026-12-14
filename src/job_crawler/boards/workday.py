"""Workday job board."""

import asyncio
import html
import logging
from datetime import UTC, datetime
from typing import Literal

import aiohttp
from pydantic import Field
from tenacity import before_sleep_log, retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

from job_crawler.core.board import Board
from job_crawler.core.job import Job, Location

logger = logging.getLogger(__name__)


# ------------------------------ #
# --- CONSTANTS ---------------- #
# ------------------------------ #


# Maximum page size accepted by the Workday API
_PAGE_SIZE = 20

# Body of a postings request, without the ``offset`` of the page
_PAGE_QUERY = {"appliedFacets": {}, "limit": _PAGE_SIZE, "searchText": ""}

# Applied to every request to the Workday API
_retry = retry(
	retry=retry_if_exception_type((aiohttp.ClientError, TimeoutError)),
	wait=wait_exponential_jitter(initial=1, max=30),
	stop=stop_after_attempt(4),
	before_sleep=before_sleep_log(logger, logging.INFO),
	reraise=True,
)


# ------------------------------ #
# --- WORKDAY ------------------ #
# ------------------------------ #


class Workday(Board):
	"""Board backed by the Workday job board API."""

	ats: Literal["workday"] = Field(default="workday", description="Applicant tracking system hosting the board.")

	# Workday settings, from the company file
	tenant: str = Field(description="Company name in `<tenant>.<instance>.myworkdayjobs.com`.")
	instance: str = Field(description="Workday server in `<tenant>.<instance>.myworkdayjobs.com`, e.g. `wd3`.")
	site: str = Field(description="Career site name, the first path segment of the board's URL.")

	def __str__(self) -> str:
		return f"workday:{self.tenant}/{self.site}"

	@property
	def _postings_url(self) -> str:
		return f"https://{self.tenant}.{self.instance}.myworkdayjobs.com/wday/cxs/{self.tenant}/{self.site}/jobs"

	def _posting_url(self, external_path: str) -> str:
		return f"https://{self.tenant}.{self.instance}.myworkdayjobs.com/wday/cxs/{self.tenant}/{self.site}{external_path}"

	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		pages = [await self._fetch_json(session, "POST", self._postings_url, json={**_PAGE_QUERY, "offset": 0})]
		offsets = range(_PAGE_SIZE, pages[0].get("total", 0), _PAGE_SIZE)
		page_requests = (
			self._fetch_json(session, "POST", self._postings_url, json={**_PAGE_QUERY, "offset": o}) for o in offsets
		)
		pages += await asyncio.gather(*page_requests)
		paths = [item["externalPath"] for page in pages for item in page.get("jobPostings", []) if "externalPath" in item]
		posting_requests = (self._fetch_json(session, "GET", self._posting_url(path)) for path in paths)
		details = await asyncio.gather(*posting_requests, return_exceptions=True)
		postings: list[dict] = []
		for path, detail in zip(paths, details, strict=True):
			if isinstance(detail, BaseException):
				logger.warning("%s: failed to fetch posting %s: %s", self, path, detail)
			elif "jobPostingInfo" not in detail:
				logger.warning("%s: posting %s has no jobPostingInfo.", self, path)
			else:
				postings.append(detail["jobPostingInfo"])
		return postings

	@_retry
	async def _fetch_json(self, session: aiohttp.ClientSession, method: str, url: str, **kwargs) -> dict:
		async with session.request(method, url, **kwargs) as response:
			response.raise_for_status()
			return await response.json()

	def _to_job(self, posting: dict) -> Job:
		posted_at = posting.get("startDate")
		return Job(
			source=str(self),
			source_id=posting["id"],
			title=posting["title"],
			description_html=html.unescape(posting.get("jobDescription", "")),
			url=posting["externalUrl"],
			locations=self._resolve_locations(posting),
			posted_at=datetime.fromisoformat(posted_at).replace(tzinfo=UTC) if posted_at else None,
		)

	@staticmethod
	def _resolve_locations(posting: dict) -> list[Location]:
		country = (posting.get("country") or {}).get("descriptor")
		city = posting.get("location")
		main = [Location(country=country, city=city)] if country or city else []
		return main + [Location(city=name) for name in posting.get("additionalLocations") or [] if name and name.strip()]
