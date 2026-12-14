"""Workable job board."""

from datetime import UTC, datetime
from typing import Literal

import aiohttp
from pydantic import Field

from job_crawler.core.board import Board
from job_crawler.core.job import Job, Location
from job_crawler.utils.http import request_json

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

	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		data = await request_json(session, "GET", self._postings_url)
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
