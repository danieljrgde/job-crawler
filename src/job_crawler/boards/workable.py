"""Workable job board."""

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


# Applied to every request to the Workable API
_retry = retry(
	retry=retry_if_exception_type((aiohttp.ClientError, TimeoutError)),
	wait=wait_exponential_jitter(initial=1, max=30),
	stop=stop_after_attempt(4),
	before_sleep=before_sleep_log(logger, logging.INFO),
	reraise=True,
)


# ------------------------------ #
# --- WORKABLE ----------------- #
# ------------------------------ #


class Workable(Board):
	"""Board backed by the Workable job board API."""

	ats: Literal["workable"] = Field(default="workable", description="Applicant tracking system hosting the board.")

	# Workable settings, from the company file
	slug: str = Field(description="The company's board name in `apply.workable.com/<slug>`.")

	def __str__(self) -> str:
		return f"workable:{self.slug}"

	@property
	def _postings_url(self) -> str:
		return f"https://apply.workable.com/api/v1/widget/accounts/{self.slug}?details=true"

	@_retry
	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		async with session.get(self._postings_url) as response:
			response.raise_for_status()
			data = await response.json()
		return data.get("jobs", [])

	def _to_job(self, posting: dict) -> Job:
		posted_at = posting.get("published_on")
		return Job(
			source=str(self),
			source_id=posting["shortcode"],
			title=posting["title"],
			description_html=posting.get("description", ""),
			url=posting["url"],
			locations=self._resolve_locations(posting),
			department=posting.get("department") or None,
			posted_at=datetime.fromisoformat(posted_at).replace(tzinfo=UTC) if posted_at else None,
		)

	@staticmethod
	def _resolve_locations(posting: dict) -> list[Location]:
		places = (place for place in posting.get("locations") or [] if not place.get("hidden"))
		parts = ((place.get("country"), place.get("region"), place.get("city")) for place in places)
		return [Location(country=country, state=state, city=city) for country, state, city in parts if country or state or city]
