"""Base class shared by every job board."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
	import aiohttp

	from job_crawler.core.job import Job

logger = logging.getLogger(__name__)

# ------------------------------ #
# --- MODELS ------------------- #
# ------------------------------ #


class Board(BaseModel, ABC):
	"""A job board: its fields are the settings from a company file."""

	model_config = ConfigDict(extra="forbid", frozen=True)

	@abstractmethod
	def __str__(self) -> str:
		"""Return a short label identifying this board in logs, e.g. ``greenhouse:stripe``."""

	async def fetch_jobs(self, session: aiohttp.ClientSession) -> list[Job]:
		"""Return the board's current jobs."""
		jobs: list[Job] = []
		for posting in await self._fetch_postings(session):
			try:
				job = self._to_job(posting)
				jobs.append(job)
			except (KeyError, TypeError, ValueError):
				logger.exception("%s: failed to convert posting %s.", self, posting.get("id"))
		return jobs

	@abstractmethod
	async def _fetch_postings(self, session: aiohttp.ClientSession) -> list[dict]:
		"""Return the board's raw postings, each with an ``id`` key."""

	@abstractmethod
	def _to_job(self, posting: dict) -> Job:
		"""Convert one raw posting into a ``Job``."""
