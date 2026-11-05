"""
test/test_ops_settings.py — this worker tells the portal what tenant.yaml
declares, by AgentSmith's Ops contract (contract/ops/v1).

THE GAP THIS CLOSES. AgentSmith's own worker (`agentsmith/worker.py`) reports the
declared settings at start-up. This repository runs its own `worker.py`, so that
report never ran here, and the portal never learned the $5 budget cap
`tenant.yaml` declares. The run status and dead letters already go through the
runtime (gateway, dead-letter queue); the settings were the one record nothing
sent.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
WORKER = REPO / "worker.py"

from agents import _framework  # noqa: E402,F401 — the runtime, installed or a checkout
from agentsmith import ops_contract  # noqa: E402


def _worker_module():
    spec = importlib.util.spec_from_file_location("kyc_worker_under_test", WORKER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_declared_settings_are_what_the_portal_gets() -> None:
    """The budget cap tenant.yaml declares, and no note: in particular none
    about a replay secret written in a committed file."""
    message, notes = ops_contract.settings_from_tenant_yaml(REPO)
    assert message.budget_cap_usd == 5.0
    assert notes == [], notes


def test_the_worker_sends_them_under_its_token(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list = []
    monkeypatch.setattr(ops_contract, "send", lambda message, **_: sent.append(message) or 200)
    monkeypatch.setenv(ops_contract.URL_ENV, "https://portal.example")
    monkeypatch.setenv(ops_contract.TOKEN_ENV, "aso_test-not-a-real-token")

    _worker_module()._report_settings()

    expected, _ = ops_contract.settings_from_tenant_yaml(REPO)
    assert sent == [expected]


def test_without_a_token_nothing_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list = []
    monkeypatch.setattr(ops_contract, "send", lambda message, **_: sent.append(message) or 200)
    monkeypatch.setenv(ops_contract.URL_ENV, "https://portal.example")
    monkeypatch.delenv(ops_contract.TOKEN_ENV, raising=False)

    _worker_module()._report_settings()

    assert sent == []


def test_reported_after_env_is_loaded_and_before_the_worker_runs() -> None:
    """`.env` carries OPS_PORTAL_URL and OPS_PORTAL_TOKEN: reporting first would
    always find neither. Reporting after `Worker(...)` would leave the portal
    without the cap for as long as the first workflow takes. From the AST, not a
    text search: worker.py's comments name these calls."""
    lines: dict[str, int] = {}
    for node in ast.walk(ast.parse(WORKER.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            lines.setdefault(node.func.id, node.lineno)
    assert "_report_settings" in lines, "worker.py never reports its settings"
    assert lines["load_env_file"] < lines["_report_settings"] < lines["Worker"]
