"""Ashby job board."""

from datetime import UTC, datetime
from typing import Literal

import aiohttp
from pydantic import Field

from job_crawler.core.board import Board
from job_crawler.core.job import Job, Location
from job_crawler.utils.http import request_json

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

	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		data = await request_json(session, "GET", self._postings_url)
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
