"""Terminal sessions exercise the real graph without a network or credentials."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def session(text, *args):
    return subprocess.run(
        [sys.executable, "-m", "course_workflow", "chat", *args],
        input=text,
        text=True,
        capture_output=True,
        cwd=ROOT,
        check=False,
        env={k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")},
    )


def test_terminal_answers_typed_questions_and_saves_each_run(tmp_path):
    log = tmp_path / "terminal.jsonl"
    result = session(
        "What is the convolution output-size formula?\nHow many biases are used?\n/quit\n",
        "--model",
        "fake",
        "--fake-decision",
        "sufficient",
        "--passage-id",
        "b4:p128",
        "--log",
        str(log),
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("Status: ANSWERED") == 2
    assert "Sources:" in result.stdout
    assert "F26-block4-CNN-317p.pdf" in result.stdout
    assert "page 128" in result.stdout
    assert "Run ID:" in result.stdout and "Trace:" in result.stdout
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    assert [r["question"] for r in rows] == [
        "What is the convolution output-size formula?",
        "How many biases are used?",
    ]
    assert rows[0]["run_id"] != rows[1]["run_id"]
    assert all(r["result"]["status"] == "answered" for r in rows)
    assert "OFFLINE" in result.stdout


def test_terminal_defaults_to_all_prepared_evidence_without_gold_keys(tmp_path):
    log = tmp_path / "all.jsonl"
    result = session(
        "What dropout value is mandatory for full credit?\n/quit\n",
        "--model",
        "fake",
        "--log",
        str(log),
    )
    assert result.returncode == 0, result.stderr
    assert "38" in result.stdout and "fixture" in result.stdout.lower()
    assert "Status: ABSTAINED" in result.stdout
    assert "not" in result.stdout.lower() and "retrieval" in result.stdout.lower()
    record = json.loads(log.read_text())
    assert len(record["retrieved_passages"]) == 38
    assert record["retrieval_mode"] == "static-fixture-no-search"
    assert record["model_mode"] == "fake"


def test_terminal_help_sources_blank_and_eof_do_not_run_questions(tmp_path):
    log = tmp_path / "unused.jsonl"
    result = session(
        "\n/help\n/sources\n", "--model", "fake", "--passage-id", "b4:p128", "--log", str(log)
    )
    assert result.returncode == 0, result.stderr
    assert "/quit" in result.stdout
    assert "b4:p128" in result.stdout
    assert not log.exists()


def test_terminal_honors_retrieval_limit(tmp_path):
    log = tmp_path / "limit.jsonl"
    result = session(
        "What do these materials say?\n/quit\n",
        "--model",
        "fake",
        "--retrieval-limit",
        "1",
        "--log",
        str(log),
    )
    assert result.returncode == 0, result.stderr
    assert len(json.loads(log.read_text())["retrieved_passages"]) == 1


def test_terminal_live_missing_key_shows_setup_and_records_error(tmp_path):
    if (ROOT / ".env").exists():
        return  # Never load user credentials for this subprocess test.
    log = tmp_path / "missing.jsonl"
    result = session("What is dropout?\n", "--log", str(log))
    assert result.returncode == 1
    assert "Status: ERROR" in result.stdout
    assert "configuration_error" in result.stdout
    assert "GEMINI_API_KEY" in result.stdout
    assert json.loads(log.read_text())["result"]["error_category"] == "configuration_error"


def test_terminal_does_not_offer_oracle_mode_for_arbitrary_input(tmp_path):
    result = session(
        "/quit\n",
        "--model",
        "fake",
        "--evidence-mode",
        "oracle",
        "--log",
        str(tmp_path / "unused.jsonl"),
    )
    assert result.returncode == 2
    assert "invalid choice" in result.stderr
