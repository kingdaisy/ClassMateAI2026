"""Experiment accounting and preflight checks; no live model calls."""

import json
import sys

import pytest

from corpus.db import CorpusDB
from eval import run_verifier_comparison as runner


def bank():
    return [{"id": "1", "q": "Q?", "options": {"A": "a"}, "answer": "A"}]


def row(condition, status, choice=None):
    return {
        "id": "1",
        "condition": condition,
        "trace": {
            "result": {"status": status, "choice": choice, "citations": []},
            "model_calls": [],
            "retrieved_passages": [],
        },
    }


def test_pending_pair_not_reported_as_a_zero_quality_result(tmp_path):
    runner.report(tmp_path, bank(), [row("legacy", "answered", "A")], "running")
    assert json.loads((tmp_path / "paired-metrics.json").read_text()) == {}
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["completed_outcomes"] == 1 and status["complete_pairs"] == 0


def test_error_remains_in_matched_denominator(tmp_path):
    runner.report(
        tmp_path,
        bank(),
        [row("legacy", "answered", "A"), row("deepeval", "error")],
        "stage_completed",
    )
    scores = json.loads((tmp_path / "paired-metrics.json").read_text())
    assert scores["legacy"]["mcq_accuracy_all"] == 1
    assert scores["deepeval"]["mcq_accuracy_all"] == 0
    assert scores["deepeval"]["errors"] == 1


def test_duplicate_condition_rejected():
    with pytest.raises(ValueError):
        runner.validate_rows(bank(), [row("legacy", "error"), row("legacy", "answered", "A")])


def test_missing_key_does_not_call_model_or_create_fake_outcomes(tmp_path, monkeypatch):
    runner.write_json(tmp_path / "selected-bank.json", bank())
    with CorpusDB(tmp_path / "corpus.db"):
        pass
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(runner, "load_local_env", lambda: None)
    monkeypatch.setattr(runner, "PacedModel", lambda *a: pytest.fail("must not call model"))
    monkeypatch.setattr(sys, "argv", ["runner", "--out", str(tmp_path), "--limit", "1", "--run"])
    assert runner.main() == 2
    assert not (tmp_path / "runs.jsonl").exists()
    assert (
        json.loads((tmp_path / "status.json").read_text())["state"] == "blocked_missing_gemini_key"
    )


def test_interrupted_calls_retained_without_raw_exception(tmp_path):
    item = {"id": "1", "condition": "deepeval"}
    runner.append_jsonl(
        tmp_path / "invocations.jsonl", {**item, "event": "start", "task": "faithfulness_truths"}
    )
    runner.append_jsonl(
        tmp_path / "invocations.jsonl", {**item, "event": "error", "http_status": 503}
    )
    trace = runner.interrupted_trace(tmp_path, item, "Q?", RuntimeError("SECRET"))
    assert trace["result"]["status"] == "error"
    assert trace["model_calls"][0]["http_status"] == 503
    assert "SECRET" not in str(trace)
