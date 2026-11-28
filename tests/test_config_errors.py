# SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
# SPDX-License-Identifier: MIT
"""Configuration precedence, API-key rules, error mapping, secret redaction and the CLI."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest
import structlog

from nasa_mcp.__main__ import main
from nasa_mcp.config import API_KEY_ENV, ConfigError, load_config
from nasa_mcp.errors import UpstreamError, map_upstream
from nasa_mcp.logging import mask, redact_secrets, register_secret, setup_logging
from nasa_mcp.upstream.redact import redact_text, redact_url, token_identity
from tests.fixture_router import TEST_TOKEN

ROOT = Path(__file__).resolve().parent.parent


def test_defaults_and_precedence(tmp_path: Path) -> None:
    cfg = load_config(environ={})
    assert cfg.server.transport == "stdio" and cfg.server.port == 8080
    assert cfg.rate.default.rps == 2.0 and cfg.nasa.demo_key_fallback
    yaml_path = tmp_path / "c.yaml"
    yaml_path.write_text(
        "server:\n  port: 9000\n  log_level: DEBUG\nservices:\n  disabled: [tle]\n"
    )
    env = {
        "NASA_MCP_SERVER__PORT": "9100",
        "NASA_MCP_SERVER__ALLOWED_HOSTS": "a.example, b.example",
        "NASA_MCP_CACHE__TTL_S__ARCHIVE": "60",
        "NASA_MCP_RATE__OVERRIDES__SSD__RPS": "0.5",
        "UNRELATED": "x",
    }
    cfg = load_config(yaml_path, environ=env, cli={"server": {"port": 9200}})
    assert cfg.server.port == 9200  # CLI > env > YAML
    assert cfg.server.log_level == "DEBUG" and cfg.services.disabled == ["tle"]
    assert cfg.server.allowed_hosts == ["a.example", "b.example"]
    assert cfg.cache.ttl_s.archive == 60
    assert cfg.rate.overrides["ssd"].rps == 0.5 and cfg.rate.overrides["ssd"].concurrency == 2


def test_key_only_from_env(tmp_path: Path) -> None:
    for field in ("api_key", "token"):
        yaml_path = tmp_path / f"{field}.yaml"
        yaml_path.write_text(f"nasa:\n  {field}: {TEST_TOKEN}\n")
        with pytest.raises(ConfigError) as info:
            load_config(yaml_path, environ={})
        assert TEST_TOKEN not in str(info.value) and API_KEY_ENV in str(info.value)
    cfg = load_config(environ={API_KEY_ENV: TEST_TOKEN})
    assert cfg.api_key() == TEST_TOKEN
    dumped = json.dumps(cfg.model_dump_redacted())
    assert TEST_TOKEN not in dumped and '"api_key": "***"' in dumped
    assert load_config(environ={API_KEY_ENV: ""}).api_key() is None


def test_key_mode_resolution() -> None:
    from nasa_mcp.server import resolve_key

    cfg = load_config(environ={API_KEY_ENV: TEST_TOKEN})
    assert resolve_key(cfg, "stdio") == (TEST_TOKEN, "personal")
    assert resolve_key(cfg, "http") == ("DEMO_KEY", "demo")  # operator key not spent over HTTP
    cfg.nasa.allow_key_in_http_mode = True
    assert resolve_key(cfg, "http") == (TEST_TOKEN, "personal")
    bare = load_config(environ={"NASA_MCP_NASA__DEMO_KEY_FALLBACK": "false"})
    assert resolve_key(bare, "stdio") == (None, "none")


@pytest.mark.parametrize(
    ("env", "fragment"),
    [
        ({"NASA_MCP_LIMITS__MAX_RESULT_BYTES": "1"}, "limits.max_result_bytes"),
        ({"NASA_MCP_LIMITS__ADQL_MAX_ROWS": "99999"}, "adql_max_rows"),
        ({"NASA_MCP_SERVER__BOGUS": "1"}, "server.bogus"),
        ({"NASA_MCP_SERVER__PORT": "not-a-port"}, "server.port"),
        ({"NASA_MCP_RATE__DEFAULT__RPS": "0"}, "rate.default.rps"),
    ],
)
def test_invalid_config_names_setting_not_value(env: dict[str, str], fragment: str) -> None:
    with pytest.raises(ConfigError) as info:
        load_config(environ=env)
    assert fragment in str(info.value)
    assert "not-a-port" not in str(info.value)


def test_bad_yaml_and_env_conflict(tmp_path: Path) -> None:
    p = tmp_path / "bad.yaml"
    p.write_text("server: [unclosed\n")
    with pytest.raises(ConfigError, match="not valid YAML"):
        load_config(p, environ={})
    p.write_text("- a list\n")
    with pytest.raises(ConfigError, match="mapping"):
        load_config(p, environ={})
    with pytest.raises(ConfigError, match="cannot read"):
        load_config(tmp_path / "missing.yaml", environ={})
    with pytest.raises(ConfigError, match="conflicts"):
        load_config(environ={"NASA_MCP_CACHE__TTL_S": "1",
                             "NASA_MCP_CACHE__TTL_S__ARCHIVE": "2"})  # fmt: skip


@pytest.mark.parametrize(
    ("exc", "code", "reason"),
    [
        (UpstreamError("status", "denied", status=401), "auth_required", "token_rejected"),
        (UpstreamError("status", "no", status=403), "upstream_forbidden", "forbidden"),
        (
            UpstreamError("status", '{"error":{"code":"API_KEY_INVALID"}}', status=403),
            "auth_required",
            "token_rejected",
        ),
        (UpstreamError("status", "slow down", status=429, retry_after_s=5), "rate_limited", None),
        (UpstreamError("status", "oops", status=502), "upstream_unavailable", "server_error"),
        (UpstreamError("status", "teapot", status=418), "upstream_error", None),
        (UpstreamError("transport", "ConnectError"), "upstream_unavailable", "transport"),
        (UpstreamError("timeout", "ReadTimeout"), "upstream_unavailable", "timeout"),
        (UpstreamError("drift", "changed"), "upstream_error", "drift"),
        (UpstreamError("parse", "bad json"), "upstream_error", "unparseable"),
        (UpstreamError("host", "refused"), "upstream_error", "redirect_not_allowed"),
    ],
)
def test_map_upstream(exc: UpstreamError, code: str, reason: str | None) -> None:
    err = map_upstream(exc)
    assert err.code == code
    if reason:
        assert err.details["reason"] == reason
    payload = err.to_payload()["error"]
    assert set(payload) >= {"code", "message", "details"}


def test_redact_url_and_identity() -> None:
    register_secret(TEST_TOKEN)
    url = (
        f"https://api.nasa.gov/neo/rest/v1/feed?api_key={TEST_TOKEN}&start_date=2026-11-27&token=k"
    )
    red = redact_url(url)
    assert TEST_TOKEN not in red and "token=***" in red and "api_key=***" in red
    assert "start_date=2026-11-27" in red
    body = redact_text('{"next": "http://api.nasa.gov/x?page=1&api_key=OTHERKEY"}')
    assert "OTHERKEY" not in body and "api_key=***" in body
    ident = token_identity(TEST_TOKEN)
    assert ident.startswith("tok:") and len(ident) == 16 and TEST_TOKEN not in ident
    assert token_identity(None) == "anon"


def test_secret_redaction(capsys: pytest.CaptureFixture[str]) -> None:
    register_secret(TEST_TOKEN)
    assert mask(f"token {TEST_TOKEN}") == "token ***"
    assert mask({"authorization": "x", "nested": [TEST_TOKEN]}) == {
        "authorization": "***",
        "nested": ["***"],
    }
    event = redact_secrets(None, "info", {"event": "x", "token": "abc", "url": f"u?t={TEST_TOKEN}"})
    assert event["token"] == "***" and TEST_TOKEN not in event["url"]
    setup_logging("info", "http")
    structlog.get_logger("t").info("leak.check", value=TEST_TOKEN, authorization="Bearer zz")
    logging.getLogger("stdlib").warning("stdlib %s", TEST_TOKEN)
    err = capsys.readouterr().err
    assert TEST_TOKEN not in err and "leak.check" in err
    setup_logging("info", "stdio")


@pytest.mark.parametrize("transport", ["http", "stdio"])
def test_secret_redaction_in_tracebacks(capsys: pytest.CaptureFixture[str], transport: str) -> None:
    # Ported regression from daymet-mcp f02e34f: redaction must run after format_exc_info, and
    # stdlib (uvicorn) tracebacks are masked by the filter.
    register_secret(TEST_TOKEN)
    setup_logging("info", transport)
    try:
        raise RuntimeError(f"upstream said: token={TEST_TOKEN}")
    except RuntimeError:
        structlog.get_logger("t").exception("tool.crash", note=TEST_TOKEN)
        logging.getLogger("uvicorn.error").exception("stdlib crash")
    err = capsys.readouterr().err
    assert "tool.crash" in err and "RuntimeError" in err and "stdlib crash" in err
    assert err.count("Traceback") == 2
    assert TEST_TOKEN not in err
    setup_logging("info", "stdio")


def test_cli_print_config_and_version(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(API_KEY_ENV, TEST_TOKEN)
    main(["--print-config", "--port", "8181", "--transport", "http", "--host", "127.0.0.2"])
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["server"]["port"] == 8181 and data["nasa"]["api_key"] == "***"
    assert TEST_TOKEN not in out
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0
    assert "nasa-mcp 0.1.0" in capsys.readouterr().out


def test_cli_config_error_exits_2(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("NASA_MCP_SERVER__PORT", "0")
    with pytest.raises(SystemExit) as info:
        main(["--print-config"])
    assert info.value.code == 2
    assert "server.port" in capsys.readouterr().err


def test_cli_offline_check(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as info:
        main(["--check", "--log-level", "WARNING"])
    assert info.value.code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] and len(report["tools"]) == 37


def test_example_files_are_valid() -> None:
    cfg = load_config(ROOT / "config.yaml.example", environ={})
    assert cfg.server.transport == "stdio"
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    for line in env_example.splitlines():
        assert not line.strip() or line.startswith("#"), "no live values in .env.example"
    assert API_KEY_ENV in env_example
