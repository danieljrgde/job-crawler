"""SmartRecruiters job board."""

import asyncio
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


# Maximum page size accepted by the SmartRecruiters API
_PAGE_SIZE = 100

# Applied to every request to the SmartRecruiters API
_retry = retry(
	retry=retry_if_exception_type((aiohttp.ClientError, TimeoutError)),
	wait=wait_exponential_jitter(initial=1, max=30),
	stop=stop_after_attempt(4),
	before_sleep=before_sleep_log(logger, logging.INFO),
	reraise=True,
)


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
		pages = [await self._fetch_json(session, self._postings_url, params={"limit": _PAGE_SIZE, "offset": 0})]
		offsets = range(_PAGE_SIZE, pages[0].get("totalFound", 0), _PAGE_SIZE)
		page_requests = (
			self._fetch_json(session, self._postings_url, params={"limit": _PAGE_SIZE, "offset": o}) for o in offsets
		)
		pages += await asyncio.gather(*page_requests)
		ids = [item["id"] for page in pages for item in page.get("content", []) if "id" in item]
		posting_requests = (self._fetch_json(session, self._posting_url(posting_id)) for posting_id in ids)
		details = await asyncio.gather(*posting_requests, return_exceptions=True)
		postings: list[dict] = []
		for posting_id, detail in zip(ids, details, strict=True):
			if isinstance(detail, BaseException):
				logger.warning("%s: failed to fetch posting %s: %s", self, posting_id, detail)
			else:
				postings.append(detail)
		return postings

	@_retry
	async def _fetch_json(self, session: aiohttp.ClientSession, url: str, **kwargs) -> dict:
		async with session.get(url, **kwargs) as response:
			response.raise_for_status()
			return await response.json()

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
