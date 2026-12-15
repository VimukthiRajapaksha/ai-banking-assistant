"""The operator route POST /tasks, the health check, and the published schema."""

import asyncio
import json

import httpx
import pytest

from ai_lending_credit_agent.agent import TaskResult
from ai_lending_credit_agent.server import build_app

from .conftest import APP


async def runner(application_id: str) -> TaskResult:
    await asyncio.sleep(0.05)
    return TaskResult(application_id, "COMPLETE", "", None)


def client_for(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent")


def test_health(settings):
    async def go():
        async with client_for(build_app(settings, runner)) as client:
            return await client.get("/health")

    assert asyncio.run(go()).json() == {"status": "ok"}


def test_tasks_is_not_mounted_without_a_key(settings):
    async def go():
        async with client_for(build_app(settings, runner)) as client:
            return await client.post("/tasks", json={"application_id": APP}, headers={"X-API-Key": "x"})

    assert asyncio.run(go()).status_code == 404


def test_tasks_requires_the_key_and_a_valid_id_and_refuses_a_duplicate(settings, monkeypatch):
    monkeypatch.setenv("AGENT_TASK__API_KEY", "operator-key-0123456789")
    from ai_lending_credit_agent.settings import Settings

    settings = Settings()

    async def go():
        async with client_for(build_app(settings, runner)) as client:
            ok = {"X-API-Key": "operator-key-0123456789"}
            body = {"application_id": APP}
            return [
                (await client.post("/tasks", json=body)).status_code,                                  # no key
                (await client.post("/tasks", json=body, headers={"X-API-Key": "wrong"})).status_code,   # wrong key
                (await client.post("/tasks", json={"application_id": "app-1"}, headers=ok)).status_code,  # bad id
                (await client.post("/tasks", json=body, headers=ok)).status_code,                       # started
                (await client.post("/tasks", json=body, headers=ok)).status_code,                       # duplicate
            ]

    assert asyncio.run(go()) == [401, 401, 422, 202, 409]


def test_tasks_answers_429_at_the_cap(settings, monkeypatch):
    monkeypatch.setenv("AGENT_TASK__API_KEY", "k" * 20)
    monkeypatch.setenv("AGENT_TASK__MAX_CONCURRENT", "1")
    from ai_lending_credit_agent.settings import Settings

    settings = Settings()

    async def go():
        async with client_for(build_app(settings, runner)) as client:
            h = {"X-API-Key": "k" * 20}
            first = await client.post("/tasks", json={"application_id": APP}, headers=h)
            second = await client.post("/tasks", json={"application_id": "app-00000001"}, headers=h)
            return first.status_code, second.status_code

    assert asyncio.run(go()) == (202, 429)


def test_the_published_schema_lists_tasks_and_health_only(settings, monkeypatch):
    monkeypatch.setenv("AGENT_TASK__API_KEY", "k" * 20)
    from ai_lending_credit_agent.settings import Settings

    paths = set(build_app(Settings(), runner).openapi()["paths"])
    assert paths == {"/tasks", "/health"}


def test_an_empty_key_header_is_never_accepted(settings, monkeypatch):
    monkeypatch.setenv("AGENT_TASK__API_KEY", "k" * 20)
    from ai_lending_credit_agent.settings import Settings

    async def go():
        async with client_for(build_app(Settings(), runner)) as client:
            return (await client.post("/tasks", json={"application_id": APP}, headers={"X-API-Key": ""})).status_code

    assert asyncio.run(go()) == 401


def test_the_published_schema_documents_the_error_answers(settings, monkeypatch):
    monkeypatch.setenv("AGENT_TASK__API_KEY", "k" * 20)
    from ai_lending_credit_agent.settings import Settings

    responses = build_app(Settings(), runner).openapi()["paths"]["/tasks"]["post"]["responses"]
    assert {"202", "401", "409", "429"} <= set(responses)


@pytest.mark.parametrize("outcome, status", [("started", 202), ("duplicate", 409), ("busy", 429), ("limited", 429)])
def test_post_tasks_maps_every_start_outcome(settings, monkeypatch, outcome, status):
    monkeypatch.setenv("AGENT_TASK__API_KEY", "k" * 20)
    from ai_lending_credit_agent.settings import Settings

    async def go():
        app = build_app(Settings(), runner)
        monkeypatch.setattr(app.state.tasks, "start", lambda *a, **k: outcome)
        async with client_for(app) as client:
            return (await client.post("/tasks", json={"application_id": APP}, headers={"X-API-Key": "k" * 20})).status_code

    assert asyncio.run(go()) == status


def test_post_tasks_does_not_answer_started_for_an_outcome_it_does_not_know(settings, monkeypatch):
    monkeypatch.setenv("AGENT_TASK__API_KEY", "k" * 20)
    from ai_lending_credit_agent.settings import Settings

    async def go():
        app = build_app(Settings(), runner)
        monkeypatch.setattr(app.state.tasks, "start", lambda *a, **k: "something-new")
        async with client_for(app) as client:
            return (await client.post("/tasks", json={"application_id": APP}, headers={"X-API-Key": "k" * 20})).status_code

    assert asyncio.run(go()) == 500
