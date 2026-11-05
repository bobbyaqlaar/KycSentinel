"""
worker.py — Temporal worker entrypoint (mirrors examples/oil-price-agent).

Usage:
    export TENANT_ID=kyc-sentinel TEMPORAL_ADDRESS=localhost:7233
    python3 worker.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Resolves the framework: a no-op when agentsmith-runtime is installed, or a
# sys.path bootstrap when AGENTSMITH_DIR points at a live checkout. Two more
# inserts (runtime/ and runtime/workflows/) used to be needed here because the
# runtime wasn't a package (framework G6).
from agents import _framework  # noqa: E402,F401

from agentsmith.temporal_client import connect as connect_temporal  # noqa: E402
from temporalio.worker import Worker  # noqa: E402

from agentsmith.workflows.base_workflow import (  # noqa: E402
    dlq_enqueue_activity,
    self_correct_payload_activity,
)
from workflows.activities import (  # noqa: E402
    analyst_activity,
    approve_activity,
    intake_activity,
    research_activity,
)
from workflows.kyc_workflow import KycApplicationWorkflow  # noqa: E402


from agentsmith.config import load_env_file, resolve  # noqa: E402



REPO_ROOT = Path(__file__).resolve().parent


def _report_settings() -> None:
    """What tenant.yaml declares the portal should know — the budget cap, the
    replay webhook URL — sent once at start-up by the Ops contract
    (contract/ops/v1), under this app's own OPS_PORTAL_TOKEN. AgentSmith's own
    worker does this in agentsmith/worker.py; this worker is the repository's
    own, so until now the portal never learned the $5 cap. Fail-open: a portal
    that is down or refuses never stops the worker (the runtime says so once),
    and with no token nothing is sent."""
    from agentsmith import ops_contract

    message, notes = ops_contract.settings_from_tenant_yaml(REPO_ROOT)
    for note in notes:
        print(f"[worker] NOTE: {note}", file=sys.stderr)
    if not ops_contract.configured():
        return
    if ops_contract.send(message) == 200:
        print("[worker] settings reported to the portal (Ops contract)", file=sys.stderr)


async def main() -> None:
    address = os.environ.get("TEMPORAL_ADDRESS", "localhost:7233")
    # `workflow.task_queue: kyc-sentinel` has been declared in tenant.yaml since
    # the scaffold and was read by nothing — this line carried a second copy of
    # it as a default. Env still overrides, for running two workers off one
    # checkout.
    task_queue = resolve("workflow.task_queue", env_var="TASK_QUEUE", default="default")
    # .env first, before anything reads configuration. The runtime loads no
    # config file of its own, so a worker started outside a shell that had
    # already exported everything ran silently on defaults — including a $150
    # budget cap where tenant.yaml declares $5.
    load_env_file()

    # Install telemetry BEFORE the worker starts. Until this, the tenant built
    # to exercise every layer of the framework installed no TracerProvider at
    # all, so every `agent_span()` in it was a no-op and no span ever reached
    # Phoenix. The documented three-step recipe produced zero correct setups
    # here; one call cannot be half-done. It carries the Resource
    # (service/project/environment/owner) and the processor that stamps
    # tenant.id and agent.role onto every span.
    #
    # `configure_telemetry` rather than `configure_tracing` because metrics were
    # in the same position and it took longer to notice: `configure_metrics()`
    # had no caller anywhere, so every counter in agentsmith/metrics.py wrote into
    # a proxy meter that was never resolved. Same failure, one signal over.
    #
    # The OTLP endpoint is no longer resolved here. A local `_otlp_exporter()`
    # used to read AGENT_PHOENIX_ENDPOINT and append `/v1/traces` — one of four
    # copies of that logic across two languages, only one of which handled an
    # endpoint that already names the path. agentsmith/otlp.py is the one copy now.
    from agentsmith.tracing import configure_telemetry

    configure_telemetry()
    _report_settings()

    # NOT YET: `agentsmith.version.warn_if_declared_version_differs()`, which warns
    # when this file's `framework.version` declaration disagrees with the
    # installed package. It landed in the framework AFTER the v1.3.0 tag this
    # repo pins, so importing it here would ImportError on a real `docker build`
    # — the exact break the pin bump fixed this morning, and
    # test/test_pin_satisfies_the_code.py caught it within minutes of my
    # introducing it. Add the call when the pin next moves.

    client = await connect_temporal()   # address + TEMPORAL_TLS + timeout, one place
    worker = Worker(
        client,
        task_queue=task_queue,
        workflows=[KycApplicationWorkflow],
        activities=[
            intake_activity,
            research_activity,
            analyst_activity,
            approve_activity,
            dlq_enqueue_activity,
            self_correct_payload_activity,
        ],
    )
    print(f"KYC Sentinel worker on {address} queue={task_queue}")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
