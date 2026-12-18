"""The gateway's webhook: it parses untrusted input and must ALWAYS answer an empty 200."""

import asyncio
import base64
import json

import httpx
import pytest

from ai_lending_document_agent.agent import TaskResult
from ai_lending_document_agent.server import build_app, trigger_from_payload

from .conftest import APP

STATUSES = ["SUBMITTED"]


def payload(*, code=201, method="POST", body=None, template="/applications", **over) -> bytes:
    body = {"id": APP, "status": "SUBMITTED", "documents": []} if body is None else body
    data = {
        "responseCode": code,
        "responseBody": base64.b64encode(json.dumps(body).encode()).decode(),
        "invocationContext": {"method": method, "pathTemplate": template, "requestId": "r1"},
    }
    data.update(over)
    return json.dumps(data).encode()


def test_a_created_application_triggers():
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
    payload(body={"id": APP, "status": "PAPERS_COMPLETE"}),
    payload(body={"id": APP}), payload(body={"status": "SUBMITTED"}),
    payload(body={"id": "app-1", "status": "SUBMITTED"}),
    payload(body={"id": "APP-1A2B3C4D", "status": "SUBMITTED"}),
    payload(body={"id": "app-1a2b3c4d/../x", "status": "SUBMITTED"}),
    payload(body={"id": 5, "status": "SUBMITTED"}), payload(body=[1, 2]), payload(body="text"),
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


def test_a_valid_event_starts_one_task_and_a_repeat_during_it_runs_once_more_after_it(settings):
    async def go():
        started = []
        release = asyncio.Event()

        async def runner(application_id: str) -> TaskResult:
            started.append(application_id)
            await release.wait()
            return TaskResult(application_id, "COMPLETE", "done", "PAPERS_COMPLETE")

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
    # the repeat arrived while the first run was going: one more run follows it, not two, and not none
    assert started == [APP, APP] and running_during == 1 and running_after == 0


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
                body = {"id": f"app-0000000{n}", "status": "SUBMITTED"}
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
    from ai_lending_document_agent import server as server_module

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
        return TaskResult(application_id, "COMPLETE", "turnover was 1,170,006", "PAPERS_COMPLETE")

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


def _tasks(runner, **kwargs):
    from ai_lending_document_agent import server as server_module

    return server_module.RunningTasks(runner, max_concurrent=3, **kwargs)


def test_calls_during_a_run_are_remembered_and_cost_one_more_run(settings, caplog):
    import logging

    async def go():
        runs, release = [], asyncio.Event()

        async def runner(application_id: str) -> TaskResult:
            runs.append(application_id)
            if len(runs) == 1:
                await release.wait()
            return TaskResult(application_id, "COMPLETE", "", None)

        tasks = _tasks(runner)
        assert tasks.start(APP) == "started"
        await asyncio.sleep(0.01)
        assert [tasks.start(APP), tasks.start(APP), tasks.start(APP)] == ["duplicate"] * 3
        release.set()
        await asyncio.sleep(0.1)
        return runs, len(tasks), tasks._again

    with caplog.at_level(logging.INFO):
        runs, running, again = asyncio.run(go())
    assert runs == [APP, APP] and running == 0 and again == set()
    assert "again" in caplog.text


def test_an_operators_call_during_a_run_is_refused_and_not_remembered(settings):
    async def go():
        runs, release = [], asyncio.Event()

        async def runner(application_id: str) -> TaskResult:
            runs.append(application_id)
            await release.wait()
            return TaskResult(application_id, "COMPLETE", "", None)

        tasks = _tasks(runner)
        tasks.start(APP)
        await asyncio.sleep(0.01)
        assert tasks.start(APP, operator=True) == "duplicate"
        release.set()
        await asyncio.sleep(0.1)
        return runs

    assert asyncio.run(go()) == [APP]


def test_a_remembered_call_is_dropped_when_the_agent_is_stopping(settings):
    async def go():
        runs = []

        async def runner(application_id: str) -> TaskResult:
            runs.append(application_id)
            await asyncio.sleep(10)
            return TaskResult(application_id, "COMPLETE", "", None)

        tasks = _tasks(runner)
        tasks.start(APP)
        await asyncio.sleep(0.01)
        tasks.start(APP)
        task = tasks._running[APP]
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await asyncio.sleep(0.05)
        return runs, len(tasks)

    assert asyncio.run(go()) == ([APP], 0)


def test_a_failed_run_still_runs_again_for_a_call_made_during_it(settings):
    async def go():
        runs, release = [], asyncio.Event()

        async def runner(application_id: str) -> TaskResult:
            runs.append(application_id)
            if len(runs) == 1:
                await release.wait()
                raise RuntimeError("the model was unreachable")
            return TaskResult(application_id, "COMPLETE", "", None)

        tasks = _tasks(runner)
        tasks.start(APP)
        await asyncio.sleep(0.01)
        tasks.start(APP)
        release.set()
        await asyncio.sleep(0.1)
        return runs

    assert asyncio.run(go()) == [APP, APP]
