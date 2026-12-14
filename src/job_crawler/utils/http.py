"""HTTP requests shared by every job board."""

import logging

import aiohttp
from tenacity import (
	before_sleep_log,
	retry,
	retry_if_exception,
	retry_if_exception_type,
	stop_after_attempt,
	wait_exponential_jitter,
)

logger = logging.getLogger(__name__)


# ------------------------------ #
# --- CONSTANTS ---------------- #
# ------------------------------ #


# Network failures worth retrying
_TRANSIENT_ERRORS = (aiohttp.ClientConnectionError, aiohttp.ClientPayloadError, TimeoutError)

# Response statuses worth retrying: rate limited (429) and server errors (5xx)
_TRANSIENT_STATUSES = frozenset({429, 500, 502, 503, 504})

# Applied to every request
_retry = retry(
	retry=retry_if_exception_type(_TRANSIENT_ERRORS)
	| retry_if_exception(lambda e: isinstance(e, aiohttp.ClientResponseError) and e.status in _TRANSIENT_STATUSES),
	wait=wait_exponential_jitter(initial=1, max=30),
	stop=stop_after_attempt(4),
	before_sleep=before_sleep_log(logger, logging.INFO),
	reraise=True,
)


# ------------------------------ #
# --- HTTP --------------------- #
# ------------------------------ #


@_retry
async def request_json(session: aiohttp.ClientSession, method: str, url: str, **kwargs):
	"""Send a request and return its JSON body, retrying transient failures."""
	async with session.request(method, url, **kwargs) as response:
		response.raise_for_status()
		return await response.json()
