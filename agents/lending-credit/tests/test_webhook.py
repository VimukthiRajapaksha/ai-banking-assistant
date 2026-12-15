"""The gateway's webhook: it parses untrusted input and must ALWAYS answer an empty 200."""

import asyncio
import base64
import json

import httpx
import pytest

from ai_lending_credit_agent.agent import TaskResult
from ai_lending_credit_agent.server import build_app, trigger_from_payload

from .conftest import APP

STATUSES = ["PAPERS_COMPLETE", "ANALYSIS"]


def payload(*, code=201, method="POST", body=None, template="/applications", **over) -> bytes:
    body = {"id": APP, "status": "PAPERS_COMPLETE", "documents": []} if body is None else body
    data = {
        "responseCode": code,
        "responseBody": base64.b64encode(json.dumps(body).encode()).decode(),
        "invocationContext": {"method": method, "pathTemplate": template, "requestId": "r1"},
    }
    data.update(over)
    return json.dumps(data).encode()


def test_a_response_with_a_trigger_status_triggers():
    assert trigger_from_payload(payload(), STATUSES) == APP


def test_a_patch_response_with_a_trigger_status_triggers():
    assert trigger_from_payload(payload(code=200, method="PATCH"), STATUSES) == APP


def test_the_path_template_is_optional():
    data = json.loads(payload())
    del data["invocationContext"]["pathTemplate"]
    assert trigger_from_payload(json.dumps(data).encode(), STATUSES) == APP


@pytest.mark.parametrize("raw", [
    b"", b"not json", b"[]", b"null", b'{"responseCode": 201}',
    payload(code=400), payload(code=500), payload(code=199), payload(code=True), payload(code="201"),
    payload(method="GET"), payload(method=None), payload(invocationContext=None),
    payload(body={"id": APP, "status": "SUBMITTED"}),
    payload(body={"id": APP}), payload(body={"status": "PAPERS_COMPLETE"}),
    payload(body={"id": "app-1", "status": "PAPERS_COMPLETE"}),
    payload(body={"id": "APP-1A2B3C4D", "status": "PAPERS_COMPLETE"}),
    payload(body={"id": "app-1a2b3c4d/../x", "status": "PAPERS_COMPLETE"}),
    payload(body={"id": 5, "status": "PAPERS_COMPLETE"}), payload(body=[1, 2]), payload(body="text"),
    payload(responseBody="!!!not base64"), payload(responseBody=""), payload(responseBody=None),
    payload(responseBody=base64.b64encode(b"not json").decode()),
])
def test_anything_else_is_ignored(raw):
    assert trigger_from_payload(raw, STATUSES) is None


def test_a_deeply_nested_body_is_ignored_not_a_crash():
    deep = base64.b64encode(("[" * 100_000).encode()).decode()
    assert trigger_from_payload(payload(responseBody=deep), STATUSES) is None


# ---- the route ----

def make_client(settings, runner):
    app = build_app(settings, runner)
    return app, httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent")


def post(client, content, **headers):
    return client.post("/webhooks/loan-api/handle-response", content=content, headers=headers)


async def never(application_id: str) -> TaskResult:  # pragma: no cover
    raise AssertionError("must not run")


@pytest.mark.parametrize("content,headers", [
    (b"", {}), (b"garbage", {"content-type": "application/json"}), (b"{}", {"content-type": "text/plain"}),
    (b"\xff\xfe", {"content-type": "application/octet-stream"}), (b"[1,2,3]", {"content-type": "application/json"}),
    (payload(code=500), {}), (payload(method="GET"), {}),
])
def test_the_route_answers_an_empty_200_for_anything(settings, content, headers):
    async def go():
        app, client = make_client(settings, never)
        async with client:
            return await post(client, content, **headers), len(app.state.tasks)

    response, running = asyncio.run(go())
    assert (response.status_code, response.content) == (200, b"") and running == 0


def test_a_valid_event_starts_exactly_one_task_and_a_repeat_is_ignored(settings):
    async def go():
        started = []
        release = asyncio.Event()

        async def runner(application_id: str) -> TaskResult:
            started.append(application_id)
            await release.wait()
            return TaskResult(application_id, "COMPLETE", "done", "SUBMITTED")

        app, client = make_client(settings, runner)
        async with client:
            first = await post(client, payload())
            await asyncio.sleep(0.05)
            second = await post(client, payload(code=200, method="PATCH"))  # the same application again
            running_during = len(app.state.tasks)
            release.set()
            await asyncio.sleep(0.05)
            return first, second, started, running_during, len(app.state.tasks)

    first, second, started, running_during, running_after = asyncio.run(go())
    assert first.status_code == second.status_code == 200 and first.content == second.content == b""
    assert started == [APP] and running_during == 1 and running_after == 0


def test_the_cap_drops_extra_triggers_with_a_warning(settings, caplog):
    settings.task.max_concurrent = 2

    async def go():
        release = asyncio.Event()

        async def runner(application_id: str) -> TaskResult:
            await release.wait()
            return TaskResult(application_id, "COMPLETE", "", None)

        app, client = make_client(settings, runner)
        async with client:
            for n in range(3):
                body = {"id": f"app-0000000{n}", "status": "PAPERS_COMPLETE"}
                await post(client, payload(body=body))
            await asyncio.sleep(0.05)
            count = len(app.state.tasks)
            release.set()
            await asyncio.sleep(0.05)
            return count

    with caplog.at_level("WARNING"):
        assert asyncio.run(go()) == 2
    assert "app-00000002" in caplog.text and "POST /tasks" in caplog.text


def test_a_failing_task_is_logged_and_does_not_break_the_route(settings, caplog):
    async def runner(application_id: str) -> TaskResult:
        raise RuntimeError("model unavailable")

    async def go():
        app, client = make_client(settings, runner)
        async with client:
            response = await post(client, payload())
            await asyncio.sleep(0.05)
            return response, len(app.state.tasks)

    with caplog.at_level("ERROR"):
        response, running = asyncio.run(go())
    assert response.status_code == 200 and running == 0 and "model unavailable" in caplog.text


def test_the_webhook_is_not_in_the_published_schema(settings):
    app = build_app(settings, never)
    assert not any("webhooks" in path for path in app.openapi()["paths"])


def test_an_exception_inside_the_handler_still_gets_an_empty_200(settings, monkeypatch):
    from ai_lending_credit_agent import server as server_module

    def boom(*args, **kwargs):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(server_module, "trigger_from_payload", boom)

    async def go():
        app, client = make_client(settings, never)
        async with client:
            return await post(client, payload())

    response = asyncio.run(go())
    assert (response.status_code, response.content) == (200, b"")


def test_an_oversized_body_is_ignored_with_an_empty_200(settings):
    async def go():
        app, client = make_client(settings, never)
        async with client:
            return await post(client, b"x" * (300 * 1024)), len(app.state.tasks)

    response, running = asyncio.run(go())
    assert (response.status_code, response.content, running) == (200, b"", 0)


def test_the_models_summary_is_not_logged_unless_trace_content_is_on(settings, caplog):
    async def runner(application_id: str) -> TaskResult:
        return TaskResult(application_id, "COMPLETE", "turnover was 1,170,006", "SUBMITTED")

    async def go(trace_content: bool):
        settings.runtime.trace_content = trace_content
        app, client = make_client(settings, runner)
        async with client:
            await post(client, payload())
            await asyncio.sleep(0.05)

    with caplog.at_level("INFO"):
        asyncio.run(go(False))
        assert "1,170,006" not in caplog.text
        asyncio.run(go(True))
    assert "1,170,006" in caplog.text


def test_a_cancelled_task_is_logged(settings, caplog):
    async def go():
        async def runner(application_id: str) -> TaskResult:
            await asyncio.sleep(30)

        app, client = make_client(settings, runner)
        async with client:
            await post(client, payload())
            await asyncio.sleep(0.05)
            for task in list(app.state.tasks._running.values()):
                task.cancel()
            await asyncio.sleep(0.05)

    with caplog.at_level("WARNING"):
        asyncio.run(go())
    assert "was cancelled" in caplog.text


@pytest.mark.parametrize("status", ["PAPERS_COMPLETE", "ANALYSIS"])
def test_both_trigger_statuses_start_a_task(status):
    assert trigger_from_payload(payload(code=200, method="PATCH", body={"id": APP, "status": status}), STATUSES) == APP


@pytest.mark.parametrize("status", ["SUBMITTED", "WAITING_FOR_OWNER", "MANUAL_WORK", "READY_FOR_DECISION", "APPROVED", "DECLINED"])
def test_the_other_statuses_do_not(status):
    assert trigger_from_payload(payload(code=200, method="PATCH", body={"id": APP, "status": status}), STATUSES) is None


def test_the_assessments_own_move_to_analysis_is_ignored_while_its_task_runs(settings):
    """The assess PATCH answers ANALYSIS, the gateway calls this webhook, and the task is still running."""
    async def go():
        release = asyncio.Event()

        async def runner(application_id: str) -> TaskResult:
            await release.wait()
            return TaskResult(application_id, "RECOMMENDED", "s", "READY_FOR_DECISION")

        app, client = make_client(settings, runner)
        async with client:
            await post(client, payload(code=200, method="PATCH"))
            await post(client, payload(code=200, method="PATCH", body={"id": APP, "status": "ANALYSIS"}))
            running = len(app.state.tasks)
            release.set()
            await asyncio.sleep(0.05)
            return running, len(app.state.tasks)

    assert asyncio.run(go()) == (1, 0)


def test_runs_per_application_are_limited_and_an_operator_rerun_is_not(settings, caplog):
    settings.task.max_runs_per_application = 2

    async def go():
        async def runner(application_id: str) -> TaskResult:
            return TaskResult(application_id, "RECOMMENDED", "s", "READY_FOR_DECISION")

        app, client = make_client(settings, runner)
        async with client:
            for _ in range(3):
                await post(client, payload(code=200, method="PATCH"))
                await asyncio.sleep(0.05)
            return app.state.tasks.start(APP, operator=True)  # the operator's re-run is not held to the limit

    with caplog.at_level("WARNING"):
        operator = asyncio.run(go())
    assert "runs in the last hour" in caplog.text
    assert operator == "started"


def test_a_forged_call_that_stops_at_the_pre_check_does_not_use_up_the_real_budget(settings):
    """Calls whose real status is not a trigger status run no model; they must not count as runs."""
    settings.task.max_runs_per_application = 1

    async def go():
        async def runner(application_id: str) -> TaskResult:
            return TaskResult(application_id, "IGNORED", "status is SUBMITTED", "SUBMITTED")

        app, client = make_client(settings, runner)
        async with client:
            for _ in range(5):
                await post(client, payload(code=200, method="PATCH"))
                await asyncio.sleep(0.05)
            return app.state.tasks.start(APP)

    assert asyncio.run(go()) == "started"  # the budget of one run is still whole


def test_expired_entries_are_swept_when_many_applications_have_been_seen(settings, monkeypatch):
    from ai_lending_credit_agent import server as server_module

    async def go():
        async def runner(application_id: str) -> TaskResult:
            return TaskResult(application_id, "RECOMMENDED", "s", "READY_FOR_DECISION")

        tasks = server_module.RunningTasks(runner, max_concurrent=1000, max_runs_per_application=3)
        monkeypatch.setattr(server_module, "SWEEP_ABOVE", 10)
        for n in range(30):
            tasks.start(f"app-{n:08x}")
        await asyncio.sleep(0.1)
        now = server_module.time.monotonic()
        monkeypatch.setattr(server_module.time, "monotonic", lambda: now + server_module.RUN_WINDOW_SECONDS + 1)
        tasks.start("app-ffffffff")
        return len(tasks._starts)

    assert asyncio.run(go()) == 1
