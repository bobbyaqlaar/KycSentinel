"""test/test_telemetry_smoke_probes.py — the smoke emitter's part in AgentSmith's
security contract (contract/security/v1, `redaction`): when the provider hands
probes in SECURITY_REDACTION_PROBES, one span carries them in `input.value` with
`security.redaction.probe: true`; when nothing is asked, no such span exists.
Whether they leave redacted is the provider's check, run in CI against this script.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

SMOKE = Path(__file__).resolve().parents[1] / "scripts" / "telemetry_smoke.py"


@pytest.fixture()
def smoke(monkeypatch):
    spec = importlib.util.spec_from_file_location("telemetry_smoke", SMOKE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(trace, "get_tracer", lambda name, *a, **k: provider.get_tracer(name))
    return module, exporter


def test_the_probes_are_planted_in_one_marked_span(smoke, monkeypatch):
    module, exporter = smoke
    probes = ["probe one", "probe two"]
    monkeypatch.setenv(module.PROBES_ENV, json.dumps(probes))

    assert module.plant_probes() is True
    [span] = exporter.get_finished_spans()
    assert span.attributes[module.PROBE_ATTRIBUTE] is True
    assert all(p in span.attributes["input.value"] for p in probes)


def test_nothing_is_planted_when_nothing_is_asked(smoke, monkeypatch):
    module, exporter = smoke
    monkeypatch.delenv(module.PROBES_ENV, raising=False)

    assert module.plant_probes() is False
    assert exporter.get_finished_spans() == ()
