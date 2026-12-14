"""Companies whose job boards are crawled, loaded from ``data/companies/*.toml``."""

import functools
import tomllib
from importlib.resources import files
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, HttpUrl, ValidationError

from job_crawler.boards import AnyBoard
from job_crawler.utils.gics import Gics, get_gics

# ------------------------------ #
# --- MODELS ------------------- #
# ------------------------------ #


class Company(BaseModel):
	"""A company whose job postings we crawl."""

	model_config = ConfigDict(extra="forbid", frozen=True)

	slug: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", description="Unique kebab-case key: the company file's name.")
	name: str = Field(description="Company name, e.g. `Stripe`.")
	website: HttpUrl = Field(description="Company homepage.")
	gics: Annotated[Gics, BeforeValidator(lambda v: get_gics(v) if isinstance(v, str) else v)] = Field(
		description="Industry classification, given in the file as a sub-industry key, e.g. `application-software`.",
	)
	board: AnyBoard = Field(description="The job board the company posts its openings on.")


# ------------------------------ #
# --- LOADING ------------------ #
# ------------------------------ #


@functools.cache
def get_companies() -> dict[str, Company]:
	"""Return every company, keyed by slug."""
	companies: dict[str, Company] = {}
	for path in sorted((files("job_crawler") / "data" / "companies").iterdir(), key=lambda p: p.name):
		if not path.name.endswith(".toml"):
			continue
		slug = path.name.removesuffix(".toml")
		try:
			companies[slug] = Company.model_validate({"slug": slug, **tomllib.loads(path.read_text())})
		except (ValidationError, tomllib.TOMLDecodeError) as e:
			e.add_note(f"in company file {path.name}")
			raise
	return companies
