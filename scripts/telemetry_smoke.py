#!/usr/bin/env python3
"""
scripts/telemetry_smoke.py — one offline run of this app, exporting its telemetry.

    python3 scripts/telemetry_smoke.py

Installs the providers the way `worker.py` does (`configure_telemetry()`, the
endpoint from the standard OTEL_EXPORTER_OTLP_* variables), runs the F-scenario
drivers with the fake gateway, and flushes. It is what CI hands AgentSmith's
telemetry conformance:

    agentsmith conformance --port telemetry --emitter "python3 scripts/telemetry_smoke.py"

which points the export at a receiver local to the job and judges what arrives
against contract/telemetry/v1 — so nothing is sent anywhere, and a run that
exports nothing fails rather than passes.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


PROBES_ENV = "SECURITY_REDACTION_PROBES"
PROBE_ATTRIBUTE = "security.redaction.probe"


def plant_probes() -> bool:
    """The security contract's redaction check (AgentSmith contract/security/v1):
    when the provider hands probes in SECURITY_REDACTION_PROBES, export one span
    carrying them in `input.value`, through the providers and redaction this
    process installed — so what is checked is what the worker ships. Nothing
    when nothing is asked."""
    import json

    from opentelemetry import trace

    raw = os.environ.get(PROBES_ENV, "").strip()
    if not raw:
        return False
    probes = [str(p) for p in json.loads(raw)]
    with trace.get_tracer("kyc_sentinel.redaction_probe").start_as_current_span("redaction.probe") as span:
        span.set_attribute(PROBE_ATTRIBUTE, True)
        span.set_attribute("input.value", "\n".join(probes))
    return True


def main() -> int:
    os.environ.setdefault("KYC_FAKE_LLM", "1")
    from agentsmith.tracing import configure_telemetry

    providers = configure_telemetry(metrics_interval_ms=1_000)
    plant_probes()
    import demo

    asyncio.run(demo.main("all"))
    for provider in providers.values():
        if provider is not None and hasattr(provider, "shutdown"):
            provider.shutdown()  # flushes: a short-lived process otherwise drops its batch
    return 0


if __name__ == "__main__":
    sys.exit(main())
