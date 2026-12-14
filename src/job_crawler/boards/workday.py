"""Workday job board."""

import asyncio
import html
import logging
from datetime import UTC, datetime
from typing import Literal

import aiohttp
from pydantic import Field

from job_crawler.core.board import Board
from job_crawler.core.job import Job, Location
from job_crawler.utils.http import request_json

logger = logging.getLogger(__name__)


# ------------------------------ #
# --- CONSTANTS ---------------- #
# ------------------------------ #


# Maximum page size accepted by the Workday API
_PAGE_SIZE = 20

# Body of a postings request, without the ``offset`` of the page
_PAGE_QUERY = {"appliedFacets": {}, "limit": _PAGE_SIZE, "searchText": ""}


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
		first = await self._fetch_page(session, 0)
		offsets = range(_PAGE_SIZE, first.get("total", 0), _PAGE_SIZE)
		pages = [first, *await asyncio.gather(*(self._fetch_page(session, offset) for offset in offsets))]
		paths = self._collect_posting_paths(pages)
		postings = await asyncio.gather(*(self._fetch_posting(session, path) for path in paths))
		return [posting for posting in postings if posting is not None]

	async def _fetch_page(self, session: aiohttp.ClientSession, offset: int) -> dict:
		return await request_json(session, "POST", self._postings_url, json={**_PAGE_QUERY, "offset": offset})

	@staticmethod
	def _collect_posting_paths(pages: list[dict]) -> list[str]:
		items = (item for page in pages for item in page.get("jobPostings", []))
		return list(dict.fromkeys(item["externalPath"] for item in items if "externalPath" in item))

	async def _fetch_posting(self, session: aiohttp.ClientSession, path: str) -> dict | None:
		try:
			detail = await request_json(session, "GET", self._posting_url(path))
		except (aiohttp.ClientError, TimeoutError) as e:
			logger.warning("%s: failed to fetch posting %s: %s", self, path, e)
			return None
		return detail.get("jobPostingInfo")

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
