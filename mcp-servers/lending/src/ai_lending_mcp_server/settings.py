"""Env-var config for the lending MCP server, namespaced LENDING_MCP_<AREA>__<FIELD>.
See .env.example for the full list."""

from __future__ import annotations

import os
from functools import cache, lru_cache

import httpx
from opentelemetry.instrumentation.utils import suppress_http_instrumentation
from pydantic import AnyHttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILES = {
    "development": ".env",
    "staging": ".env.staging",
    "production": ".env.production",
}


def _active_env_file() -> str:
    """Local-dev convenience only: .env is used unless LENDING_MCP_ENV picks
    another profile. A deployment passes real env vars; the file is a fallback."""
    env = os.getenv("LENDING_MCP_ENV", "development")
    try:
        return _ENV_FILES[env]
    except KeyError:
        raise RuntimeError(f"Unknown LENDING_MCP_ENV={env!r}, expected one of {sorted(_ENV_FILES)}") from None


_ENV_FILE = _active_env_file()


@cache
def _discover(discovery_url: str) -> dict:
    """Fetch and cache an OIDC/OAuth-AS discovery document."""
    with suppress_http_instrumentation():
        response = httpx.get(discovery_url, timeout=10.0, follow_redirects=True)
    response.raise_for_status()
    return response.json()


class OutboundOAuthSettings(BaseSettings):
    """This server's own OAuth client (client credentials) for the loan system.

    The server never uses the agent's token to call the loan system, and it
    exchanges nothing: the gateway's MCP proxy has already checked the agent.
    """

    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="LENDING_MCP_OUTBOUND_OAUTH__", extra="ignore")

    discovery_url: AnyHttpUrl
    client_id: str
    client_secret: SecretStr
    #: The loan system's resource identifier, sent as the `resource` parameter
    #: (RFC 8707); it becomes the token's audience. The token endpoint refuses
    #: the request without it (`invalid_target`) because the identity provider
    #: has more than one resource server.
    audience: str
    #: Space-separated scopes, never including apex:bank:loans:decide.
    scope: str

    @field_validator("scope")
    @classmethod
    def _never_decide(cls, value: str) -> str:
        """This server records suggestions; only a person decides. Refuse to start with the decide scope."""
        if "apex:bank:loans:decide" in value.split():
            raise ValueError("apex:bank:loans:decide must never be requested by the lending MCP server")
        return value

    @property
    def token_endpoint(self) -> str:
        return _discover(str(self.discovery_url))["token_endpoint"]


class OutboundApiSettings(BaseSettings):
    """The loan system's API, reached through the API gateway."""

    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="LENDING_MCP_OUTBOUND_API__", extra="ignore")

    #: The gateway's route for the bank API, not the backend: the gateway
    #: validates the token and enforces each operation's scope.
    base_url: AnyHttpUrl
    verify_tls: bool = True


class OutboundSettings:
    def __init__(self) -> None:
        self.oauth = OutboundOAuthSettings()  # type: ignore[call-arg]
        self.api = OutboundApiSettings()  # type: ignore[call-arg]


class RuntimeSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, env_prefix="LENDING_MCP_", extra="ignore")

    env: str = "development"
    host: str = "0.0.0.0"
    port: int = 18040
    #: Host headers this server answers to (the SDK's DNS-rebinding check).
    #: List every name a caller reaches it by, including the gateway's host.
    allowed_hosts: list[str] = ["localhost:*", "127.0.0.1:*", "[::1]:*"]
    #: The claim of the forwarded token that may bind it to one application (the OPTIONAL
    #: binding): if present it must equal the call's `application_id`. It is read
    #: WITHOUT verifying the signature: the MCP proxy has already validated the
    #: token, and this server must be reachable through the gateways only.
    application_claim: str = "application_id"
    #: Refuse a call whose token has no such claim. Off while the identity platform
    #: cannot issue it; turn it on once it does, or a missing claim stays a downgrade.
    require_application_claim: bool = False
    #: The papers every application needs, by name.
    required_papers: list[str] = ["annual_accounts", "tax_return", "bank_statements"]
    #: get_document limits.
    max_document_bytes: int = 5_000_000
    max_pages: int = 30
    max_characters: int = 60_000
    cache_entries: int = 32
    #: Concurrent conversions.
    conversion_slots: int = 2


class Settings:
    def __init__(self) -> None:
        self.outbound = OutboundSettings()
        self.runtime = RuntimeSettings()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
