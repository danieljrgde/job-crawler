"""Lever job board."""

from datetime import UTC, datetime
from typing import Literal

import aiohttp
from pydantic import Field

from job_crawler.core.board import Board
from job_crawler.core.job import Job, Location
from job_crawler.utils.http import request_json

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

	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		return await request_json(session, "GET", self._postings_url)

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
