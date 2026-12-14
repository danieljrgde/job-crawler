"""GICS (Global Industry Classification Standard) lookup."""

import functools
import tomllib
from importlib.resources import files

from pydantic import BaseModel, ConfigDict, Field

# ------------------------------ #
# --- MODELS ------------------- #
# ------------------------------ #


class Gics(BaseModel):
	"""A GICS classification, from sector down to sub-industry."""

	model_config = ConfigDict(frozen=True)

	code: str = Field(description="8-digit sub-industry code, e.g. `45103010`.")
	sector: str = Field(description="Sector name, e.g. `Information Technology`.")
	industry_group: str = Field(description="Industry group name, e.g. `Software & Services`.")
	industry: str = Field(description="Industry name, e.g. `Software`.")
	sub_industry: str = Field(description="Sub-industry name, e.g. `Application Software`.")


# ------------------------------ #
# --- LOOKUP ------------------- #
# ------------------------------ #


@functools.cache
def _gics_table() -> dict[str, Gics]:
	table = tomllib.loads((files("job_crawler") / "data" / "gics.toml").read_text())
	return {key: Gics(**entry) for key, entry in table.items()}


def get_gics(sub_industry: str) -> Gics:
	"""Return the classification for a sub-industry key, e.g. ``application-software``."""
	try:
		return _gics_table()[sub_industry]
	except KeyError:
		msg = f"unknown GICS sub-industry {sub_industry!r}; see src/job_crawler/data/gics.toml"
		raise ValueError(msg) from None
