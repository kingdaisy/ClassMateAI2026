import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from course_workflow.evaluation import load_questions, oracle_fixture
from course_workflow.fixtures import DEFAULT_PACK
from course_workflow.models import ConfigurationError, GeminiModel
from course_workflow.schemas import EvidenceAssessment

ROOT = Path(__file__).resolve().parents[1]


def command(*args):
    env = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")}
    return subprocess.run(
        [sys.executable, "-m", "course_workflow", *args],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_oracle_exposes_only_source_data():
    retriever = oracle_fixture("Q15", DEFAULT_PACK)
    question = next(q for q in load_questions(DEFAULT_PACK) if q["id"] == "Q15")
    passages = retriever.retrieve(question["question"], question["corpus_id"], 8)
    assert {p.passage_id for p in passages} == {"b7:p141", "b6:p2"}
    serialized = json.dumps([p.model_dump() for p in passages])
    assert "expected_status" not in serialized
    assert "reference_answer" not in serialized
    assert "oracle" in retriever.mode


def test_offline_question_cli(tmp_path):
    process = command(
        "question",
        "--question-id",
        "Q05",
        "--evidence-mode",
        "oracle",
        "--model",
        "fake",
        "--fake-decision",
        "sufficient",
        "--log",
        str(tmp_path / "one.jsonl"),
    )
    assert process.returncode == 0, process.stderr
    assert json.loads(process.stdout)["status"] == "answered"
    assert "fake" in process.stderr and "oracle" in process.stderr
    record = json.loads((tmp_path / "one.jsonl").read_text())
    assert record["retrieval_mode"] == "oracle-evidence-evaluator-no-search"


def test_offline_batch_loads_all_18_without_grounding_claim(tmp_path):
    process = command(
        "batch",
        "--model",
        "fake",
        "--evidence-mode",
        "oracle",
        "--log",
        str(tmp_path / "batch.jsonl"),
    )
    assert process.returncode == 0, process.stderr
    summary = json.loads(process.stdout)
    assert summary["count"] == 18
    assert sum(summary["statuses"].values()) == 18
    assert "not grounding accuracy" in summary["note"]
    assert len((tmp_path / "batch.jsonl").read_text().splitlines()) == 18


def test_missing_key_live_cli_is_error_and_logged(tmp_path):
    # No local .env is created by this implementation.
    if (ROOT / ".env").exists():
        pytest.skip("Local user credentials exist; do not override their file")
    process = command(
        "question",
        "--question-id",
        "Q05",
        "--evidence-mode",
        "oracle",
        "--model",
        "live",
        "--log",
        str(tmp_path / "missing.jsonl"),
    )
    assert process.returncode == 1
    result = json.loads(process.stdout)
    assert result["error_category"] == "configuration_error"
    assert "GEMINI_API_KEY" in result["answer_text"]
    assert json.loads((tmp_path / "missing.jsonl").read_text())["model_mode"] == "live-gemini"


def test_gemini_sdk_contract_explicit_key_and_real_usage(monkeypatch):
    from google import genai

    calls = {}

    class Client:
        def __init__(self, **kwargs):
            calls["client"] = kwargs
            self.models = self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def generate_content(self, **kwargs):
            calls["request"] = kwargs
            return SimpleNamespace(
                text='{"decision":"insufficient"}',
                usage_metadata=SimpleNamespace(
                    prompt_token_count=12, candidates_token_count=3, total_token_count=15
                ),
            )

    monkeypatch.setattr(genai, "Client", Client)
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-unit-test-key")
    monkeypatch.setenv("GOOGLE_API_KEY", "different-synthetic-key")
    reply = GeminiModel("test-model").complete(
        task="assess", system="policy", payload={}, schema=EvidenceAssessment
    )
    assert calls["client"]["api_key"] == "synthetic-unit-test-key"
    assert calls["client"]["enterprise"] is False
    assert calls["client"]["http_options"].retry_options.attempts == 1
    assert calls["client"]["http_options"].timeout == 45000
    assert calls["request"]["config"].response_json_schema == EvidenceAssessment.model_json_schema()
    assert calls["request"]["config"].system_instruction == "policy"
    assert reply.usage["total_token_count"] == 15


def test_google_key_cannot_replace_missing_gemini_key(monkeypatch):
    monkeypatch.setattr("course_workflow.models.load_local_env", lambda: None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GOOGLE_API_KEY", "synthetic-unit-test-key")
    with pytest.raises(ConfigurationError):
        GeminiModel().complete(
            task="assess", system="policy", payload={}, schema=EvidenceAssessment
        )


def test_factory_exposes_gias_openai_transport():
    from course_workflow.models import create_model
    from course_workflow.openai_model import OpenAIModel

    model = create_model("openai", "gpt-4o-mini", inline_schema=True)
    assert isinstance(model, OpenAIModel)
    assert model.model_id == "gpt-4o-mini"
