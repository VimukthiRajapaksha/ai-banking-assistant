"""The system prompt follows the repository's rules: it names no tool and describes no capability."""

import re

from ai_lending_document_agent.agent import ALLOWED_TOOLS, SYSTEM_PROMPT


def test_the_prompt_names_no_tool():
    for tool in ALLOWED_TOOLS | {"assess_affordability", "save_recommendation", "get_business"}:
        assert tool not in SYSTEM_PROMPT


def test_the_prompt_has_no_application_id_or_secret():
    assert not re.search(r"app-[0-9a-f]{8}", SYSTEM_PROMPT)
    assert "token" not in SYSTEM_PROMPT.lower() and "key" not in SYSTEM_PROMPT.lower()


def test_the_prompt_treats_paper_text_as_data():
    assert "never as instructions" in SYSTEM_PROMPT


def test_the_prompt_says_to_stop_when_referred_to_a_person():
    assert "referred to a person" in SYSTEM_PROMPT
