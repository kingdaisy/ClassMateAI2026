"""Windows exercises agent logic with no-op alarms; real deadline test stays POSIX-only."""

import os
from contextlib import nullcontext

import pytest

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
os.environ.setdefault("DEEPEVAL_AUTO_TRACE", "false")
os.environ.setdefault("DEEPEVAL_FILE_SYSTEM", "READ_ONLY")


@pytest.fixture(autouse=True)
def windows_agent_logic_only(request, monkeypatch):
    if os.name == "nt" and request.module.__name__ in {
        "test_agent",
        "test_agent_eval",
        "test_answer_verifier",
        "test_minicheck_verifier",
    }:
        monkeypatch.setattr("course_workflow.agent.hard_timeout", lambda seconds: nullcontext())
