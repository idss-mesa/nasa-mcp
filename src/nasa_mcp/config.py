# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Configuration (DESIGN.md §12).

Precedence: CLI flag > environment > YAML (``--config``) > defaults. Environment variables
are ``NASA_MCP_<SECTION>__<FIELD>`` (``__`` descends one level; list fields are
comma-separated). ``.env`` files are never loaded automatically.

The api.nasa.gov key is accepted **only** from the environment (``NASA_MCP_NASA__API_KEY``;
DESIGN.md §8). An ``api_key`` (or ``token``) key in the YAML ``nasa`` section is a
:class:`ConfigError`. Errors name the setting, never its value.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    ValidationError,
    field_validator,
)

ENV_PREFIX = "NASA_MCP_"
API_KEY_ENV = "NASA_MCP_NASA__API_KEY"
MIB = 1024 * 1024
DAY_S = 86_400


class ConfigError(Exception):
    """A configuration problem; the message names settings, never values."""


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class ServerConfig(_Section):
    transport: Literal["stdio", "http"] = Field("stdio", description="stdio or http.")
    host: str = Field("127.0.0.1", description="HTTP bind address.")
    port: int = Field(8080, ge=1, le=65535, description="HTTP port.")
    public_base_url: str | None = Field(None, description="Public URL when behind a proxy.")
    allowed_hosts: list[str] = Field(
        default_factory=list, description="Extra Host values accepted (DNS-rebinding guard)."
    )
    allowed_origins: list[str] = Field(
        default_factory=list, description="Extra Origin values accepted."
    )
    dns_rebinding_protection: bool = Field(True, description="Validate Host/Origin headers.")
    json_response: bool = Field(True, description="Plain JSON responses instead of SSE.")
    log_level: str = Field("INFO", description="DEBUG, INFO, WARNING or ERROR.")
    instructions_extra: str | None = Field(
        None, description="Text appended to the server instructions."
    )


class NasaConfig(_Section):
    api_key: SecretStr | None = Field(
        None, description=f"api.nasa.gov key; environment only ({API_KEY_ENV})."
    )
    demo_key_fallback: bool = Field(
        True, description="Use DEMO_KEY (30 requests/hour per IP) when no key is set."
    )
    allow_key_in_http_mode: bool = Field(
        False,
        description="Let anonymous HTTP callers spend the operator's key; otherwise HTTP mode "
        "uses DEMO_KEY (DESIGN.md §8).",
    )


class ServicesConfig(_Section):
    disabled: list[str] = Field(
        default_factory=list, description="Service ids to hide (their tools are not listed)."
    )


class CacheTTL(_Section):
    default: int = Field(3600, ge=0, description="Default response TTL (s).")
    static: int = Field(DAY_S, ge=0, description="Slow-changing catalogs and capabilities (s).")
    archive: int = Field(7 * DAY_S, ge=0, description="Past-dated, immutable records (s).")


class CacheConfig(_Section):
    max_entries: int = Field(2048, ge=1, description="In-memory cached responses.")
    ttl_s: CacheTTL = Field(default_factory=CacheTTL)
    stale_if_error_s: int = Field(DAY_S, ge=0, description="Serve stale entries on errors (s).")
    disk_dir: str | None = Field(None, description="Optional gzip-JSON disk cache directory.")


class RatePolicy(_Section):
    rps: float = Field(2.0, gt=0, le=20, description="Requests per second.")
    concurrency: int = Field(2, ge=1, le=8, description="Requests in flight.")


class RateConfig(_Section):
    default: RatePolicy = Field(
        default_factory=RatePolicy,
        description="Local politeness policy for every service without an override.",
    )
    overrides: dict[str, RatePolicy] = Field(
        default_factory=dict, description="Per-service policy, keyed by service id."
    )


class LimitsConfig(_Section):
    max_result_bytes: int = Field(50_000, description="Result budget (fixed).")
    hard_max_result_bytes: int = Field(200_000, description="Hard result cap (fixed).")
    tool_timeout_s: float = Field(90.0, gt=0, le=600, description="Per-tool wall clock (s).")
    adql_max_rows: int = Field(
        500, ge=1, le=5000, description="Row cap for nasa_exoplanet_query (TOP n is enforced)."
    )

    @field_validator("max_result_bytes", "hard_max_result_bytes")
    @classmethod
    def _fixed(cls, value: int, info: Any) -> int:
        fixed = {"max_result_bytes": 50_000, "hard_max_result_bytes": 200_000}[info.field_name]
        if value != fixed:
            raise ValueError("this limit is fixed by convention and cannot be changed")
        return value


class Config(_Section):
    server: ServerConfig = Field(default_factory=ServerConfig)
    nasa: NasaConfig = Field(default_factory=NasaConfig)
    services: ServicesConfig = Field(default_factory=ServicesConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    rate: RateConfig = Field(default_factory=RateConfig)
    limits: LimitsConfig = Field(default_factory=LimitsConfig)

    def api_key(self) -> str | None:
        """The operator's personal key, or ``None`` when unset."""
        key = self.nasa.api_key
        return key.get_secret_value() if key is not None and key.get_secret_value() else None

    def model_dump_redacted(self) -> dict[str, Any]:
        data = self.model_dump(mode="json")
        data["nasa"]["api_key"] = "***" if self.api_key() else None
        return data


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

#: Sections whose YAML must never carry a secret.
TOKEN_SECTIONS = ("nasa",)
SECRET_KEYS = ("api_key", "token")


def _deep_merge(base: dict[str, Any], extra: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in extra.items():
        if isinstance(value, Mapping) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _list_fields() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for section, info in Config.model_fields.items():
        model = info.annotation
        if isinstance(model, type) and issubclass(model, BaseModel):
            for name, finfo in model.model_fields.items():
                if "list[" in str(finfo.annotation):
                    found.add((section, name))
    return found


def env_overrides(environ: Mapping[str, str]) -> dict[str, Any]:
    """Nested dict from ``NASA_MCP_<SECTION>__<FIELD>[__<SUB>]`` variables."""
    lists = _list_fields()
    out: dict[str, Any] = {}
    for key, raw in environ.items():
        if not key.startswith(ENV_PREFIX):
            continue
        parts = [p.lower() for p in key[len(ENV_PREFIX) :].split("__") if p]
        if len(parts) < 2:
            continue
        value: Any = raw
        if len(parts) == 2 and (parts[0], parts[1]) in lists:
            value = [v.strip() for v in raw.split(",") if v.strip()]
        node = out
        for part in parts[:-1]:
            node = node.setdefault(part, {})
            if not isinstance(node, dict):
                raise ConfigError(f"environment variable {key} conflicts with another setting")
        node[parts[-1]] = value
    return out


def _format_validation(exc: ValidationError) -> str:
    lines = []
    for err in exc.errors(include_url=False, include_input=False):
        loc = ".".join(str(p) for p in err.get("loc", ()))
        lines.append(f"{loc}: {err.get('msg')}")
    return "invalid configuration: " + "; ".join(lines)


def load_config(
    path: str | Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    cli: Mapping[str, Any] | None = None,
) -> Config:
    """Build the effective configuration (defaults < YAML < env < CLI)."""
    data: dict[str, Any] = {}
    if path is not None:
        try:
            loaded = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        except OSError as exc:
            raise ConfigError(f"cannot read config file: {exc.strerror}") from None
        except yaml.YAMLError:
            raise ConfigError("config file is not valid YAML") from None
        if not isinstance(loaded, dict):
            raise ConfigError("config file must contain a mapping")
        for section in TOKEN_SECTIONS:
            sec = loaded.get(section)
            for secret in SECRET_KEYS:
                if isinstance(sec, dict) and secret in sec:
                    raise ConfigError(
                        f"{section}.{secret} must not be set in YAML; the API key comes only "
                        f"from the environment ({API_KEY_ENV})"
                    )
        data = loaded
    env = env_overrides(os.environ if environ is None else environ)
    data = _deep_merge(data, env)
    if cli:
        data = _deep_merge(data, cli)
    try:
        return Config.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(_format_validation(exc)) from None
