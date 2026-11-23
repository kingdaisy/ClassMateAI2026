"""Open-ended dataset execution: public projection, frozen inputs and safe resume."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval"))


def runner():
    import course_dataset_run

    return course_dataset_run


def test_open_question_is_passed_unchanged_without_gold_or_id():
    item = {
        "id": "coe001",
        "question": "Explain clipping.",
        "options": {},
        "gold_answer": "private",
        "expected_behavior": "answer",
    }
    assert runner().project_question(item) == {"question": "Explain clipping.", "options": None}


def test_mcq_uses_same_option_text_and_structured_options():
    public = runner().project_question(
        {"id": "x", "question": "Choose?", "options": {"A": "one", "B": "two"}}
    )
    assert public["options"] == {"A": "one", "B": "two"}
    assert "A. one\nB. two" in public["question"]
    assert "id" not in public


def test_duplicate_saved_error_is_not_overwritten(tmp_path):
    path = tmp_path / "runs.jsonl"
    row = {"id": "coe001", "condition": "gemini35", "trace": {"result": {"status": "error"}}}
    runner().append_result(path, row)
    with pytest.raises(ValueError, match="Duplicate"):
        runner().append_result(path, row)
    assert len(runner().read_results(path)) == 1


def test_stop_after_terminal_quota_and_preserve_pending_ids(tmp_path):
    items = [
        {"id": "a", "question": "One", "options": {}},
        {"id": "b", "question": "Two", "options": {}},
    ]
    calls = []

    def execute(public):
        calls.append(public)
        return {
            "result": {"status": "error", "error_category": "agent_error"},
            "model_calls": [
                {
                    "http_status": 429,
                    "transport_attempts": [{"request_sent": False, "http_status": 429}],
                }
            ],
        }

    result = runner().run_items(items, tmp_path / "runs.jsonl", "gemini35", execute)
    assert len(calls) == 1
    assert result["completed"] == 1
    assert result["unattempted_ids"] == ["b"]
    assert result["stop_reason"] == "terminal_service_status_429"


def test_resume_skips_saved_errors_and_rejects_unexpected_ids(tmp_path):
    module = runner()
    path = tmp_path / "runs.jsonl"
    module.append_result(
        path, {"id": "a", "condition": "gemini35", "trace": {"result": {"status": "error"}}}
    )
    items = [
        {"id": "a", "question": "One", "options": {}},
        {"id": "b", "question": "Two", "options": {}},
    ]
    seen = []

    def execute(public):
        seen.append(public["question"])
        return {"result": {"status": "abstained"}, "model_calls": []}

    result = module.run_items(items, path, "gemini35", execute)
    assert seen == ["Two"]
    assert result["completed"] == 2
    with pytest.raises(ValueError, match="Unexpected"):
        module.run_items(items[:1], path, "gemini35", execute)


def test_gia_offline_standin_runs_with_structured_protocol():
    from test_agent import Capture, Retriever

    from course_workflow.agent import AgentConfig, run_agent_question
    from course_workflow.offline_model import ScriptedOfflineModel

    capture = Capture()
    result = run_agent_question(
        "Explain clipping.",
        "test",
        retriever=Retriever(),
        model=ScriptedOfflineModel(),
        recorder=capture,
        config=AgentConfig(policy_format_example=True),
    )
    assert result["status"] == "answered"
    assert "offline stand-in" in result["answer_text"]
    assert capture.record["model_identifier"] == "scripted-offline-not-a-model"


def test_unstarted_report_does_not_invent_an_attempt(tmp_path):
    (tmp_path / "dataset.json").write_text(
        json.dumps([{"id": "a", "q": "Explain.", "options": {}}])
    )
    runner().report(tmp_path)
    value = json.loads((tmp_path / "summary.json").read_text())["gemini35"]
    assert value["completed"] == 0
    assert value["missing"] == 1
    assert value["offline_metrics"]["attempted"] == 0


def test_compact_report_uses_only_selected_models_and_actual_case_count(tmp_path):
    (tmp_path / "dataset.json").write_text(
        json.dumps([{"id": str(i), "q": "Explain.", "options": {}} for i in range(4)])
    )
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "dataset_name": "Compact NVIDIA pilot",
                "models": {
                    key: {} for key in ["nvidia-lightning", "nvidia-bolt", "nvidia-minimax-flash"]
                },
            }
        )
    )
    runner().report(tmp_path)
    summary = json.loads((tmp_path / "summary.json").read_text())
    assert set(summary) == {"nvidia-lightning", "nvidia-bolt", "nvidia-minimax-flash"}
    assert all(v["designated"] == 4 for v in summary.values())
    assert "Same 4 open-ended" in (tmp_path / "report.md").read_text()


def test_portable_corpus_rebuild_retains_every_passage_field(tmp_path):
    import gzip

    from corpus.db import CorpusDB, Passage

    module = runner()
    original = tmp_path / "original.db"
    with CorpusDB(original) as db:
        db.replace_document(
            "test",
            "slides/deck.pdf",
            [Passage("p", "test", "slide", "slides/deck.pdf", 1, 0, None, 0, 0, 4, "fact")],
        )
        rows = [dict(r) for r in db.conn.execute("SELECT * FROM passages")]
    snapshot = tmp_path / "snapshot.jsonl.gz"
    with gzip.open(snapshot, "wt") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    rebuilt = tmp_path / "rebuilt.db"
    module.rebuild_corpus(snapshot, rebuilt)
    assert module.corpus_hash(rebuilt) == module.corpus_hash(original)
    with pytest.raises(ValueError, match="exists"):
        module.rebuild_corpus(snapshot, rebuilt)


def test_changed_shared_admission_path_is_rejected_before_resume(tmp_path):
    from course_workflow.rate_limits import RequestLimiter

    limiter = RequestLimiter("gemini", state_dir=tmp_path / "new-state")
    settings = {
        "limits": {k: getattr(limiter, k) for k in ("rpm", "tpm", "rpd", "tpd")},
        "limiter_file": str(tmp_path / "original-state/gemini.json"),
    }
    with pytest.raises(ValueError, match="admission path"):
        runner().validate_admission(limiter, settings)


def test_keyboard_interrupt_records_partial_agent_trace_before_propagating():
    from test_agent import Capture, Retriever, Scripted, action, submit

    from course_workflow.agent import run_agent_question

    class InterruptedReview(Scripted):
        def complete(self, **kwargs):
            if kwargs["task"] == "submission_review":
                raise KeyboardInterrupt()
            return super().complete(**kwargs)

    capture = Capture()
    with pytest.raises(KeyboardInterrupt):
        run_agent_question(
            "Explain clipping.",
            "test",
            retriever=Retriever(),
            model=InterruptedReview([action("search_course", query="clipping"), submit()]),
            recorder=capture,
        )
    assert capture.record["result"]["error_category"] == "interrupted_by_user"
    assert len(capture.record["model_calls"]) == 3
    assert capture.record["model_calls"][0]["validation"] == "valid"
