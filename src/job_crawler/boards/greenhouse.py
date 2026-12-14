"""Greenhouse job board."""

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


# Applied to every request to the Greenhouse API
_retry = retry(
	retry=retry_if_exception_type((aiohttp.ClientError, TimeoutError)),
	wait=wait_exponential_jitter(initial=1, max=30),
	stop=stop_after_attempt(4),
	before_sleep=before_sleep_log(logger, logging.INFO),
	reraise=True,
)


# ------------------------------ #
# --- GREENHOUSE --------------- #
# ------------------------------ #


class Greenhouse(Board):
	"""Board backed by the Greenhouse job board API."""

	ats: Literal["greenhouse"] = Field(default="greenhouse", description="Applicant tracking system hosting the board.")

	# Greenhouse settings, from the company file
	board_token: str = Field(description="The company's board name in `boards.greenhouse.io/<board_token>`.")

	def __str__(self) -> str:
		return f"greenhouse:{self.board_token}"

	@property
	def _postings_url(self) -> str:
		return f"https://boards-api.greenhouse.io/v1/boards/{self.board_token}/jobs?content=true"

	@_retry
	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		async with session.get(self._postings_url) as response:
			response.raise_for_status()
			data = await response.json()
		return data.get("jobs", [])

	def _to_job(self, posting: dict) -> Job:
		departments = posting.get("departments") or []
		posted_at = posting.get("first_published")
		updated_at = posting.get("updated_at")
		return Job(
			source=str(self),
			source_id=str(posting["id"]),
			title=posting["title"],
			description_html=html.unescape(posting.get("content", "")),
			url=posting["absolute_url"],
			locations=self._resolve_locations(posting),
			department=departments[0]["name"] if departments else None,
			language=posting.get("language"),
			posted_at=datetime.fromisoformat(posted_at).astimezone(UTC) if posted_at else None,
			updated_at=datetime.fromisoformat(updated_at).astimezone(UTC) if updated_at else None,
		)

	@staticmethod
	def _resolve_locations(posting: dict) -> list[Location]:
		offices = posting.get("offices") or []
		places = offices if len(offices) > 1 else [posting.get("location") or {}]
		labels = (place.get("location") or place.get("name") or "" for place in places)
		return [Location(text=label) for label in labels if label.strip()]
