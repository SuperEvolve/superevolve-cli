import asyncio

import pytest

from fakes import Fake, error, events, message
from superevolve_sdk import ApiError, Retry, follow, follow_authoring_events, follow_results, models, server_events

REOPEN = Retry(attempts=3, delay=0.001)


def collect(stream):
    async def run():
        return [item async for item in stream]

    return asyncio.run(run())


async def lines(*items):
    for item in items:
        yield item


def test_a_stream_is_read_as_the_standard_reads_it():
    pings = []
    found = collect(server_events(lines("id: 1", "event: say", 'data: {"a":', "data: 1}", "", ": ping", "", "data: first", "", "data: x"), lambda: pings.append(1)))
    assert [(event.id, event.event, event.data) for event in found] == [("1", "say", '{"a":\n1}'), (None, "message", "first")]
    assert pings == [1]


def test_authoring_events_resume_after_a_cut_and_a_problem_ends_the_stream():
    def answer(request, index):
        if index == 0:
            return events([message(10, "job_state", job_id="job-1", seq=1, at="2026-12-04T00:00:00Z", data={}), ": ping\n\n"], cut=True)
        return events([message(11, "task_written", job_id="job-1", seq=2, at="2026-12-04T00:00:01Z", data={}),
                       'event: problem\ndata: {"code": "invalid_api_key", "message": "the key was revoked"}\n\n'])

    fake = Fake(answer)
    got = []

    async def read():
        async for item in follow_authoring_events(fake.client(services={"autobench": "http://autobench"}), job_id="job-1", after="9", reopen=REOPEN):
            got.append((item.id, item.event["type"]))

    with pytest.raises(ApiError) as raised:
        asyncio.run(read())
    assert (raised.value.code, raised.value.status) == ("invalid_api_key", 401)
    assert got == [("10", "job_state"), ("11", "task_written")]
    assert [(str(r.url), r.headers.get("last-event-id")) for r in fake.sent] == [
        ("http://autobench/v1/jobs/job-1/events?after_seq=9", None), ("http://autobench/v1/jobs/job-1/events?after_seq=10", None),
    ]


def test_a_stream_that_keeps_ending_before_anything_comes_is_given_up():
    from superevolve_sdk import ApiConnectionError

    fake = Fake(lambda request, _: events([]))
    client = fake.client()

    async def open_stream(last):
        return await client.send("GET", "/v1/jobs/{job_id}/events", engine="autobench", path={"job_id": "job-1"}, stream=True)

    with pytest.raises(ApiConnectionError):
        collect(follow(open_stream, last_event_id="5", is_last=lambda _: False, end_is_last=False, reopen=REOPEN))
    assert len(fake.sent) == 3


def test_a_sessions_results_replay_after_the_cursor_and_are_read_on_from_the_last_one_after_a_cut():
    def result(seq, task_id):
        return message(seq, "task_result", kind="eval_run", task_id=task_id, state="finished", scenario_id=None, summary="s", settled_at="2026-12-09T00:00:00Z")

    def answer(request, index):
        return events([result(5, "evr_1")], cut=True) if index == 0 else events([result(5, "evr_1"), result(9, "evr_2")])

    fake = Fake(answer)
    got = collect(follow_results(fake.client(services={"sessions": "http://harness"}), "sess_1", after=4, reopen=REOPEN))
    assert [(item.id, item.event.task_id) for item in got] == [("5", "evr_1"), ("9", "evr_2")]
    assert isinstance(got[0].event, models.TaskResult)
    assert [(str(r.url), r.headers.get("last-event-id")) for r in fake.sent] == [
        ("http://harness/v1/sessions/sess_1/results?after=4", None), ("http://harness/v1/sessions/sess_1/results", "5"),
    ]
