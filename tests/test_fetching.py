"""Offline checks of how boards request postings, against a fake HTTP session."""

from typing import cast

import aiohttp
import pytest
from multidict import CIMultiDict, CIMultiDictProxy
from tenacity import wait_none
from yarl import URL

from job_crawler import Greenhouse, SmartRecruiters, Workday
from job_crawler.utils.http import request_json


class FakeResponse:
	def __init__(self, status, payload):
		self.status = status
		self.payload = payload

	async def __aenter__(self):
		return self

	async def __aexit__(self, *_exc_info):
		return False

	def raise_for_status(self):
		if self.status >= 400:
			request_info = aiohttp.RequestInfo(URL(), "GET", CIMultiDictProxy(CIMultiDict()), URL())
			raise aiohttp.ClientResponseError(request_info, (), status=self.status)

	async def json(self):
		return self.payload


class FakeSession:
	"""Answers each request with ``handler(method, url, kwargs)``, a ``(status, payload)`` pair, and records it."""

	def __init__(self, handler):
		self.handler = handler
		self.calls = []

	def request(self, method, url, **kwargs):
		self.calls.append((method, url, kwargs))
		return FakeResponse(*self.handler(method, url, kwargs))

	def as_session(self) -> aiohttp.ClientSession:
		return cast("aiohttp.ClientSession", self)


@pytest.fixture(autouse=True)
def no_retry_wait(monkeypatch):
	monkeypatch.setattr(request_json.retry, "wait", wait_none())


async def test_client_error_is_not_retried():
	session = FakeSession(lambda *_: (404, None))
	with pytest.raises(aiohttp.ClientResponseError):
		await Greenhouse(board_token="acme").fetch_jobs(session.as_session())
	assert len(session.calls) == 1


async def test_server_error_is_retried():
	responses = iter([(503, None), (200, {"jobs": []})])
	session = FakeSession(lambda *_: next(responses))
	assert await Greenhouse(board_token="acme").fetch_jobs(session.as_session()) == []
	assert len(session.calls) == 2


async def test_workday_posting_on_two_pages_is_fetched_once():
	def handler(method, url, kwargs) -> tuple[int, dict]:
		if method == "POST":
			offset = kwargs["json"]["offset"]
			paths = [f"/job/{i}" for i in range(20)] if offset == 0 else ["/job/19", "/job/20"]
			return 200, {"total": 22, "jobPostings": [{"externalPath": path} for path in paths]}
		path = url.rsplit("/careers", 1)[1]
		return 200, {"jobPostingInfo": {"id": path, "title": "Engineer", "externalUrl": f"https://example.com{path}"}}

	session = FakeSession(handler)
	jobs = await Workday(tenant="acme", instance="wd3", site="careers").fetch_jobs(session.as_session())
	assert len(jobs) == 21
	assert sum(method == "GET" for method, _, _ in session.calls) == 21


async def test_smartrecruiters_posting_on_two_pages_is_fetched_once():
	def handler(_method, url, kwargs) -> tuple[int, dict]:
		if url.endswith("/postings"):
			offset = kwargs["params"]["offset"]
			ids = [str(i) for i in range(100)] if offset == 0 else ["99", "100"]
			return 200, {"totalFound": 102, "content": [{"id": posting_id} for posting_id in ids]}
		posting_id = url.rsplit("/", 1)[1]
		return 200, {"id": posting_id, "name": "Engineer", "postingUrl": f"https://example.com/{posting_id}"}

	session = FakeSession(handler)
	jobs = await SmartRecruiters(slug="Acme").fetch_jobs(session.as_session())
	assert len(jobs) == 101
	assert sum(not url.endswith("/postings") for _, url, _ in session.calls) == 101


async def test_smartrecruiters_failed_posting_is_skipped():
	def handler(_method, url, _kwargs) -> tuple[int, dict | None]:
		if url.endswith("/postings"):
			return 200, {"totalFound": 2, "content": [{"id": "1"}, {"id": "2"}]}
		if url.endswith("/2"):
			return 404, None
		return 200, {"id": "1", "name": "Engineer", "postingUrl": "https://example.com/1"}

	jobs = await SmartRecruiters(slug="Acme").fetch_jobs(FakeSession(handler).as_session())
	assert [job.source_id for job in jobs] == ["1"]
