"""Ashby job board."""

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


# Applied to every request to the Ashby API
_retry = retry(
	retry=retry_if_exception_type((aiohttp.ClientError, TimeoutError)),
	wait=wait_exponential_jitter(initial=1, max=30),
	stop=stop_after_attempt(4),
	before_sleep=before_sleep_log(logger, logging.INFO),
	reraise=True,
)


# ------------------------------ #
# --- ASHBY -------------------- #
# ------------------------------ #


class Ashby(Board):
	"""Board backed by the Ashby job board API."""

	ats: Literal["ashby"] = Field(default="ashby", description="Applicant tracking system hosting the board.")

	# Ashby settings, from the company file
	slug: str = Field(description="The company's board name in `jobs.ashbyhq.com/<slug>`.")

	def __str__(self) -> str:
		return f"ashby:{self.slug}"

	@property
	def _postings_url(self) -> str:
		return f"https://api.ashbyhq.com/posting-api/job-board/{self.slug}"

	@_retry
	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		async with session.get(self._postings_url) as response:
			response.raise_for_status()
			data = await response.json()
		return data.get("jobs", [])

	def _to_job(self, posting: dict) -> Job:
		posted_at = posting.get("publishedAt")
		return Job(
			source=str(self),
			source_id=posting["id"],
			title=posting["title"],
			description_html=posting.get("descriptionHtml", ""),
			url=posting["jobUrl"],
			locations=self._resolve_locations(posting),
			department=posting.get("department"),
			posted_at=datetime.fromisoformat(posted_at).astimezone(UTC) if posted_at else None,
		)

	@staticmethod
	def _resolve_locations(posting: dict) -> list[Location]:
		places = [posting, *(posting.get("secondaryLocations") or [])]
		labels = (place.get("location") or "" for place in places)
		return [Location(text=label) for label in labels if label.strip()]
