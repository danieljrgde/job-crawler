"""Offline checks of how boards convert raw postings, without any network calls."""

from datetime import UTC, datetime

from job_crawler import Ashby, Greenhouse, Lever, SmartRecruiters, Workable, Workday


def test_greenhouse_null_location_name():
	board = Greenhouse(board_token="acme")
	posting = {"id": 1, "title": "Engineer", "absolute_url": "https://example.com/1", "location": {"name": None}}
	assert board._to_job(posting).locations == ()  # noqa: SLF001


def test_greenhouse_missing_location():
	board = Greenhouse(board_token="acme")
	posting = {"id": 1, "title": "Engineer", "absolute_url": "https://example.com/1"}
	assert board._to_job(posting).locations == ()  # noqa: SLF001


def test_workday_null_additional_location():
	board = Workday(tenant="acme", instance="wd3", site="careers")
	posting = {
		"id": "1",
		"title": "Engineer",
		"externalUrl": "https://example.com/1",
		"location": "Paris",
		"additionalLocations": [None, " ", "Lyon"],
	}
	assert [location.city for location in board._to_job(posting).locations] == ["Paris", "Lyon"]  # noqa: SLF001


def test_lever_posting():
	board = Lever(slug="acme")
	posting = {
		"id": "abc",
		"text": "Engineer",
		"hostedUrl": "https://jobs.lever.co/acme/abc",
		"createdAt": 1786469891368,
		"categories": {"team": "Platform", "location": "Paris", "allLocations": ["Paris", "Lyon"]},
		"description": "<p>Intro</p>",
		"lists": [{"text": "Requirements", "content": "<li>Python</li>"}],
		"additional": "<p>Benefits</p>",
	}
	job = board._to_job(posting)  # noqa: SLF001
	assert job.source == "lever:acme"
	assert job.description_html == "<p>Intro</p><h3>Requirements</h3><ul><li>Python</li></ul><p>Benefits</p>"
	assert [location.text for location in job.locations] == ["Paris", "Lyon"]
	assert job.department == "Platform"
	assert job.posted_at == datetime(2026, 8, 11, 17, 38, 11, 368000, tzinfo=UTC)


def test_ashby_posting():
	board = Ashby(slug="acme")
	posting = {
		"id": "abc",
		"title": " Engineer",
		"jobUrl": "https://jobs.ashbyhq.com/acme/abc",
		"department": "Engineering",
		"location": "New York, NY",
		"secondaryLocations": [{"location": "Remote (US)"}, {"location": None}],
		"publishedAt": "2026-04-07T13:12:35.753-04:00",
	}
	job = board._to_job(posting)  # noqa: SLF001
	assert job.source == "ashby:acme"
	assert job.title == "Engineer"
	assert [location.text for location in job.locations] == ["New York, NY", "Remote (US)"]
	assert job.posted_at == datetime(2026, 4, 7, 17, 12, 35, 753000, tzinfo=UTC)


def test_smartrecruiters_posting():
	board = SmartRecruiters(slug="Acme")
	posting = {
		"id": "744000166830398",
		"name": "Engineer",
		"postingUrl": "https://jobs.smartrecruiters.com/Acme/744000166830398-engineer",
		"releasedDate": "2026-12-13T19:08:05.751Z",
		"location": {"city": "bangalore", "region": None, "country": "in"},
		"department": None,
		"function": {"id": "engineering", "label": "Engineering"},
		"language": {"code": "en"},
		"jobAd": {
			"sections": {
				"jobDescription": {"title": "Job Description", "text": "<p>Build things</p>"},
				"additionalInformation": {"title": "Additional Information", "text": ""},
			},
		},
	}
	job = board._to_job(posting)  # noqa: SLF001
	assert job.source == "smartrecruiters:Acme"
	assert job.description_html == "<h3>Job Description</h3><p>Build things</p>"
	assert [(location.city, location.country) for location in job.locations] == [("bangalore", "IN")]
	assert job.department == "Engineering"
	assert job.language == "en"
	assert job.posted_at == datetime(2026, 12, 13, 19, 8, 5, 751000, tzinfo=UTC)


def test_workable_posting():
	board = Workable(slug="acme")
	posting = {
		"shortcode": "C5803F4090",
		"title": "Engineer",
		"url": "https://apply.workable.com/j/C5803F4090",
		"description": "<p>Build things</p>",
		"department": "",
		"published_on": "2026-12-02",
		"locations": [
			{"country": "Greece", "region": "Attica", "city": "Athens", "hidden": False},
			{"country": "Greece", "region": None, "city": "Patras", "hidden": True},
		],
	}
	job = board._to_job(posting)  # noqa: SLF001
	assert job.source == "workable:acme"
	assert [(location.country, location.state, location.city) for location in job.locations] == [("Greece", "Attica", "Athens")]
	assert job.department is None
	assert job.posted_at == datetime(2026, 12, 2, tzinfo=UTC)
