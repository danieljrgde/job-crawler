"""SmartRecruiters job board."""

import asyncio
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


# Maximum page size accepted by the SmartRecruiters API
_PAGE_SIZE = 100


# ------------------------------ #
# --- SMARTRECRUITERS ---------- #
# ------------------------------ #


class SmartRecruiters(Board):
	"""Board backed by the SmartRecruiters job board API."""

	ats: Literal["smartrecruiters"] = Field(
		default="smartrecruiters",
		description="Applicant tracking system hosting the board.",
	)

	# SmartRecruiters settings, from the company file
	slug: str = Field(description="The company's board name in `jobs.smartrecruiters.com/<slug>`, e.g. `BoschGroup`.")

	def __str__(self) -> str:
		return f"smartrecruiters:{self.slug}"

	@property
	def _postings_url(self) -> str:
		return f"https://api.smartrecruiters.com/v1/companies/{self.slug}/postings"

	def _posting_url(self, posting_id: str) -> str:
		return f"https://api.smartrecruiters.com/v1/companies/{self.slug}/postings/{posting_id}"

	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		first = await self._fetch_page(session, 0)
		offsets = range(_PAGE_SIZE, first.get("totalFound", 0), _PAGE_SIZE)
		pages = [first, *await asyncio.gather(*(self._fetch_page(session, offset) for offset in offsets))]
		posting_ids = self._collect_posting_ids(pages)
		postings = await asyncio.gather(*(self._fetch_posting(session, posting_id) for posting_id in posting_ids))
		return [posting for posting in postings if posting is not None]

	async def _fetch_page(self, session: aiohttp.ClientSession, offset: int) -> dict:
		return await request_json(session, "GET", self._postings_url, params={"limit": _PAGE_SIZE, "offset": offset})

	@staticmethod
	def _collect_posting_ids(pages: list[dict]) -> list[str]:
		items = (item for page in pages for item in page.get("content", []))
		return list(dict.fromkeys(item["id"] for item in items if "id" in item))

	async def _fetch_posting(self, session: aiohttp.ClientSession, posting_id: str) -> dict | None:
		try:
			posting = await request_json(session, "GET", self._posting_url(posting_id))
		except (aiohttp.ClientError, TimeoutError) as e:
			logger.warning("%s: failed to fetch posting %s: %s", self, posting_id, e)
			return None
		return posting

	def _to_job(self, posting: dict) -> Job:
		department = posting.get("department") or posting.get("function") or {}
		posted_at = posting.get("releasedDate")
		return Job(
			source=str(self),
			source_id=posting["id"],
			title=posting["name"],
			description_html=self._resolve_description(posting),
			url=posting["postingUrl"],
			locations=self._resolve_locations(posting),
			department=department.get("label"),
			language=(posting.get("language") or {}).get("code"),
			posted_at=datetime.fromisoformat(posted_at).astimezone(UTC) if posted_at else None,
		)

	@staticmethod
	def _resolve_description(posting: dict) -> str:
		sections = ((posting.get("jobAd") or {}).get("sections") or {}).values()
		return "".join(f"<h3>{section['title']}</h3>{section['text']}" for section in sections if section.get("text"))

	@staticmethod
	def _resolve_locations(posting: dict) -> list[Location]:
		location = posting.get("location") or {}
		city, state = location.get("city"), location.get("region")
		country = (location.get("country") or "").upper() or None
		return [Location(city=city, state=state, country=country)] if city or state or country else []
