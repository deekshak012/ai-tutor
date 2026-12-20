"""Langfuse check for the eval runner (QA-01): a run's traces and scores show up in Langfuse.

Talks to the real Langfuse API, so it only runs when asked for, and only when the
Langfuse keys are set (environment or backend/.env). Run from backend/:

    pytest -m smoke tests/test_eval_runner_smoke.py

The placeholder suite makes no model calls, so this costs nothing.
"""

import time

import pytest

from app.config import Settings
from app.evals import placeholder
from app.evals.runner import run_suite
from app.gateway.tracing import langfuse_client_from_settings

pytestmark = pytest.mark.smoke


def test_an_eval_run_is_visible_in_langfuse() -> None:
    client = langfuse_client_from_settings(Settings())
    if client is None:
        pytest.skip("set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY to check Langfuse")

    report = run_suite(placeholder.SUITE, client)
    client.flush()
    assert report.passed

    # Langfuse processes what it receives asynchronously: poll until it's readable.
    deadline = time.monotonic() + 120
    traces: set[str] = set()
    while len(traces) < len(report.items) and time.monotonic() < deadline:
        time.sleep(5)
        observations = client.api.observations.get_many(session_id=report.run_id).data
        traces = {o.trace_id for o in observations if o.name == "eval.placeholder"}
    assert len(traces) == len(report.items), f"run {report.run_id} isn't fully in Langfuse"

    # Scores can take longer than traces to become readable, so they get their own wait.
    scores = []
    deadline = time.monotonic() + 600
    while not scores and time.monotonic() < deadline:
        scores = client.api.scores.get_many(trace_id=next(iter(traces))).data
        if not scores:
            time.sleep(5)
    assert [(s.name, s.value) for s in scores] == [("exact_word_count", 1.0)]
