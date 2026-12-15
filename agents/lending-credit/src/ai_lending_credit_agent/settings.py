"""Env-var config, namespaced AGENT_<AREA>__<FIELD> (the retail agent's pattern).
See .env.example for the full list."""

from __future__ import annotations

import os
from functools import lru_cache

from pydantic import AnyHttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILES = {"development": ".env", "staging": ".env.staging", "production": ".env.production"}


def _active_env_file() -> str:
    """Local-dev convenience: .env is used unless AGENT_ENV picks another profile.
    A deployment passes real environment variables; the file is only a fallback."""
    env = os.getenv("AGENT_ENV", "development")
    try:
        return _ENV_FILES[env]
    except KeyError:
        raise RuntimeError(f"Unknown AGENT_ENV={env!r}, expected one of {sorted(_ENV_FILES)}") from None


_ENV_FILE = _active_env_file()

MIN_API_KEY_LENGTH = 16


class IdentitySettings(BaseSettings):
    """This agent's own identity: a client-credentials client on the identity provider."""

    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="AGENT_IDENTITY__", extra="ignore")

    discovery_url: AnyHttpUrl
    agent_id: str
    agent_secret: SecretStr
    #: ThunderID issues scopes per resource indicator; without one the token carries none of ours.
    self_resource: str = "urn:apex:lending"
    self_scope: str = "apex:mcp:applications:read apex:mcp:business:read apex:mcp:assessment:run apex:mcp:recommendation:write"


class McpSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="AGENT_MCP__", extra="ignore")

    #: The MCP proxy's full URL, ending in /mcp (unlike the retail agent, which appends it).
    server_url: AnyHttpUrl


class LlmSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="AGENT_LLM__", extra="ignore")

    anthropic_api_key: SecretStr
    model: str = "claude-haiku-4-5-20251001"
    #: None is the provider's own endpoint. AMP's per-agent LLM proxy goes here when deployed.
    base_url: str | None = None
    #: AMP's proxy reads the key from the header "API-Key" instead of Anthropic's x-api-key.
    api_key_header: str | None = None

    @field_validator("base_url", "api_key_header", mode="before")
    @classmethod
    def _empty_is_unset(cls, value: object) -> object:
        """`.env.example` leaves these empty; an empty base URL would send requests to a relative path."""
        return None if isinstance(value, str) and not value.strip() else value


class TriggerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="AGENT_TRIGGER__", extra="ignore")

    #: A JSON list. The statuses a loan API response may carry for this agent to start.
    statuses: list[str] = ["PAPERS_COMPLETE", "ANALYSIS"]


class TaskSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="AGENT_TASK__", extra="ignore")

    max_concurrent: int = 3
    #: A normal run needs 4 to 6 tool calls.
    max_tool_calls: int = 10
    max_tokens: int = 200_000
    timeout_seconds: int = 600
    #: Runs per application id per hour (a send-back has no other limit). Counted in memory.
    max_runs_per_application: int = 3
    #: Key for the operator route POST /tasks. When unset, that route is not mounted at all.
    api_key: SecretStr | None = None

    @field_validator("api_key", mode="before")
    @classmethod
    def _key(cls, value: object) -> object:
        """An empty value means "no operator route", never "any caller may use it"; a short key is refused."""
        if isinstance(value, str):
            if not value.strip():
                return None
            if len(value) < MIN_API_KEY_LENGTH:
                raise ValueError(f"AGENT_TASK__API_KEY must be at least {MIN_API_KEY_LENGTH} characters, or empty")
        return value


class RuntimeSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="AGENT_", extra="ignore")

    env: str = "development"
    host: str = "0.0.0.0"
    port: int = 18070
    log_level: str = "INFO"
    #: Put a business's figures and the model's analysis on trace spans. Off by default.
    trace_content: bool = False


class Settings:
    def __init__(self) -> None:
        self.identity = IdentitySettings()  # type: ignore[call-arg]
        self.mcp = McpSettings()  # type: ignore[call-arg]
        self.llm = LlmSettings()  # type: ignore[call-arg]
        self.trigger = TriggerSettings()
        self.task = TaskSettings()
        self.runtime = RuntimeSettings()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
