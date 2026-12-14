"""Lever job board."""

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


# Applied to every request to the Lever API
_retry = retry(
	retry=retry_if_exception_type((aiohttp.ClientError, TimeoutError)),
	wait=wait_exponential_jitter(initial=1, max=30),
	stop=stop_after_attempt(4),
	before_sleep=before_sleep_log(logger, logging.INFO),
	reraise=True,
)


# ------------------------------ #
# --- LEVER -------------------- #
# ------------------------------ #


class Lever(Board):
	"""Board backed by the Lever job board API."""

	ats: Literal["lever"] = Field(default="lever", description="Applicant tracking system hosting the board.")

	# Lever settings, from the company file
	slug: str = Field(description="The company's board name in `jobs.lever.co/<slug>`.")

	def __str__(self) -> str:
		return f"lever:{self.slug}"

	@property
	def _postings_url(self) -> str:
		return f"https://api.lever.co/v0/postings/{self.slug}?mode=json"

	@_retry
	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		async with session.get(self._postings_url) as response:
			response.raise_for_status()
			return await response.json()

	def _to_job(self, posting: dict) -> Job:
		categories = posting.get("categories") or {}
		posted_at = posting.get("createdAt")
		return Job(
			source=str(self),
			source_id=posting["id"],
			title=posting["text"],
			description_html=self._resolve_description(posting),
			url=posting["hostedUrl"],
			locations=self._resolve_locations(posting),
			department=categories.get("department") or categories.get("team"),
			posted_at=datetime.fromtimestamp(posted_at / 1000, UTC) if posted_at else None,
		)

	@staticmethod
	def _resolve_description(posting: dict) -> str:
		lists = "".join(f"<h3>{item['text']}</h3><ul>{item['content']}</ul>" for item in posting.get("lists") or [])
		return posting.get("description", "") + lists + posting.get("additional", "")

	@staticmethod
	def _resolve_locations(posting: dict) -> list[Location]:
		categories = posting.get("categories") or {}
		labels = categories.get("allLocations") or [categories.get("location") or ""]
		return [Location(text=label) for label in labels if label.strip()]
