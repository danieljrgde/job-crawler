"""Data models for job postings crawled from company boards."""

from enum import StrEnum
from typing import ClassVar, Self
from uuid import UUID, uuid5

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, computed_field, model_validator

# ------------------------------ #
# --- ENUMS -------------------- #
# ------------------------------ #


class EmploymentType(StrEnum):
	"""Supported employment types."""

	FULL_TIME = "full_time"
	PART_TIME = "part_time"
	INTERNSHIP = "internship"
	APPRENTICESHIP = "apprenticeship"


class WorkMode(StrEnum):
	"""Supported remote/onsite working modes."""

	REMOTE = "remote"
	HYBRID = "hybrid"
	ONSITE = "onsite"


# ------------------------------ #
# --- MODELS ------------------- #
# ------------------------------ #


class Location(BaseModel):
	"""Where a job is based; at least one part is set."""

	model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

	text: str | None = Field(default=None, description="Location as the board labels it, e.g. `London; Amsterdam`.")
	country: str | None = Field(default=None, description="Country, when the board gives it as a separate value.")
	state: str | None = Field(default=None, description="State or region, when the board gives it as a separate value.")
	city: str | None = Field(default=None, description="City, when the board gives it as a separate value.")

	@model_validator(mode="after")
	def _require_a_part(self) -> Self:
		if not any((self.text, self.country, self.state, self.city)):
			msg = "a location needs at least one of text, country, state or city"
			raise ValueError(msg)
		return self


class Job(BaseModel):
	"""A single job posting, identified by ``source`` and ``source_id``."""

	model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

	# Never change it: every job id derived from it would change.
	_ID_NAMESPACE: ClassVar[UUID] = UUID("a6a8e4cf-03c7-4b65-a634-819ea5d92d8f")

	source: str = Field(min_length=1, description="Label of the board the posting came from, e.g. `greenhouse:stripe`.")
	source_id: str = Field(min_length=1, description="The board's own id for the posting.")
	title: str = Field(min_length=1, description="Job title, as the board shows it.")
	description_html: str = Field(default="", description="Full job description as HTML; empty if the board gives none.")
	url: HttpUrl = Field(description="Public page where the posting can be viewed and applied to.")
	locations: tuple[Location, ...] = Field(default=(), description="Where the job is based; empty if the board gives none.")
	department: str | None = Field(default=None, description="Department or team; the first one if the board lists several.")
	language: str | None = Field(default=None, description="Language of the posting as the board reports it, e.g. `en`.")
	posted_at: AwareDatetime | None = Field(default=None, description="When the posting was first published, in UTC.")
	updated_at: AwareDatetime | None = Field(default=None, description="When the posting was last updated, in UTC.")
	employment_type: EmploymentType | None = Field(
		default=None,
		description="Full-time, part-time, internship or apprenticeship; `None` if the board doesn't say.",
	)
	work_mode: WorkMode | None = Field(default=None, description="Remote, hybrid or onsite; `None` if the board doesn't say.")

	@computed_field
	@property
	def id(self) -> UUID:
		"""Stable id derived from ``source`` and ``source_id``."""
		return uuid5(self._ID_NAMESPACE, f"{self.source}:{self.source_id}")

	def __str__(self) -> str:
		"""Return the job title."""
		return self.title
