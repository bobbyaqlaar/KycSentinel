"""test/test_tracing.py — the pipeline emits per-step + tool-call spans
(framework G8). Proves the tenant's non-LLM work reaches a tracer, using the
framework's shipped span helpers."""

from __future__ import annotations

import asyncio

import pytest
from conftest import submission

from agents.gateway import get_gateway
from pipeline import process_application

pytest.importorskip("opentelemetry.sdk")


@pytest.fixture(scope="module")
def exporter():
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    # Build the provider the way worker.py does, so this test exercises the
    # real setup rather than a hand-assembled one. Without
    # AgentIdentityProcessor the tenant.id assertion below would only pass
    # because somebody threaded the kwarg — which is exactly how the framework
    # came to believe "every span carries tenant.id" while most did not.
    from agentsmith.tracing import AgentIdentityProcessor

    exp = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(AgentIdentityProcessor())
    provider.add_span_processor(SimpleSpanProcessor(exp))
    trace.set_tracer_provider(provider)
    if trace.get_tracer_provider() is not provider:
        pytest.skip("a different global TracerProvider is already installed")
    return exp


def test_pipeline_emits_step_and_tool_spans(exporter):
    exporter.clear()
    asyncio.run(process_application(get_gateway(), submission("sanc-005")))

    finished = exporter.get_finished_spans()
    by_name = {s.name: dict(s.attributes) for s in finished}
    # One span per pipeline step
    for step in ("agent.intake", "agent.research", "agent.analyst", "agent.judge"):
        assert step in by_name, f"missing {step}"

    assert by_name["agent.intake"]["agent.step"] == "intake"
    # Not threaded by any call site any more — bound once in pipeline.py and
    # stamped by the processor, which is the property worth asserting.
    assert by_name["agent.intake"]["tenant.id"] == "kyc-sentinel"
    assert by_name["agent.intake"]["agent.role"] == "intake"
    assert by_name["agent.judge"]["agent.role"] == "judge", "one worker, distinct roles"
    for name, attrs in by_name.items():
        assert "tenant.id" in attrs, f"{name} is unattributed"
    assert by_name["agent.research"]["agent.sanctions_hits"] >= 1
    assert by_name["agent.judge"]["agent.judge_flagged"] in (True, False)

    # Each research tool call is its own child span (ToolRegistry.invoke) —
    # sanctions_lookup among them for a sanctions applicant.
    tool_spans = {s.name for s in finished if s.name.startswith("agent.tool.")}
    assert "agent.tool.sanctions_lookup" in tool_spans


def test_every_pipeline_span_belongs_to_a_run(exporter):
    """AgentSmith's telemetry contract holds a span inside a run to tenant.id,
    agent.role and run.id; a span with no run is outside every run, and that
    check judged nothing here until the run was bound (contract/telemetry/v1)."""
    exporter.clear()
    asyncio.run(process_application(get_gateway(), submission("clean-001"), run_id="run-test-1"))
    steps = [s for s in exporter.get_finished_spans() if s.name.startswith("agent.")]
    assert steps and all(dict(s.attributes).get("run.id") == "run-test-1" for s in steps), \
        [(s.name, dict(s.attributes).get("run.id")) for s in steps]

    exporter.clear()
    asyncio.run(process_application(get_gateway(), submission("clean-001")))
    runs = {dict(s.attributes).get("run.id") for s in exporter.get_finished_spans() if s.name.startswith("agent.")}
    assert len(runs) == 1 and None not in runs, "a run of its own when the caller names none"


def test_an_activity_binds_its_role_the_tenant_and_the_workflows_run(exporter):
    """The production path: Temporal runs the activities, not process_application,
    and they bound no identity at all — no role, no run on any span."""
    temporal_testing = pytest.importorskip("temporalio.testing")
    from workflows.activities import intake_activity

    exporter.clear()
    env = temporal_testing.ActivityEnvironment()
    asyncio.run(env.run(intake_activity, {"submission": submission("clean-001")}))

    intake = [dict(s.attributes) for s in exporter.get_finished_spans() if s.name == "agent.intake"]
    assert intake, [s.name for s in exporter.get_finished_spans()]
    assert intake[0]["agent.role"] == "intake"
    assert intake[0]["tenant.id"] == "kyc-sentinel"
    assert intake[0]["run.id"] == env.info.workflow_run_id
