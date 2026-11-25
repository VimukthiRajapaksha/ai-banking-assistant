"""TurnStore: ownership, one running turn per session, and expiry."""

import pytest

from ai_banking_agent import sessions
from ai_banking_agent.sessions import TurnInProgress, TurnStore


def test_a_turn_is_returned_to_its_owner():
    store = TurnStore()
    turn = store.start("session-1", "alice")
    assert store.get(turn.turn_id, "alice") is turn
    assert turn.running


def test_another_subject_cannot_see_the_turn():
    store = TurnStore()
    turn = store.start("session-1", "alice")
    assert store.get(turn.turn_id, "mallory") is None


def test_an_unknown_turn_is_none():
    assert TurnStore().get("no-such-turn", "alice") is None


def test_one_running_turn_per_session():
    store = TurnStore()
    store.start("session-1", "alice")
    with pytest.raises(TurnInProgress):
        store.start("session-1", "alice")
    # Other sessions are unaffected.
    store.start("session-2", "alice")


def test_a_finished_turn_frees_the_session():
    store = TurnStore()
    first = store.start("session-1", "alice")
    first.finish({"reply": "done"})
    assert not first.running
    assert first.response == {"reply": "done"}
    store.start("session-1", "alice")


def test_finished_turns_expire(monkeypatch):
    store = TurnStore()
    turn = store.start("session-1", "alice")
    turn.finish({"reply": "done"})
    clock = turn.finished + sessions.TURN_RESULT_TTL_SECONDS + 1
    monkeypatch.setattr(sessions.time, "monotonic", lambda: clock)
    assert store.get(turn.turn_id, "alice") is None


def test_a_stuck_turn_is_abandoned_and_frees_the_session(monkeypatch):
    store = TurnStore()
    turn = store.start("session-1", "alice")
    clock = turn.started + sessions.TURN_MAX_RUNNING_SECONDS + 1
    monkeypatch.setattr(sessions.time, "monotonic", lambda: clock)
    assert store.get(turn.turn_id, "alice") is None
    store.start("session-1", "alice")
