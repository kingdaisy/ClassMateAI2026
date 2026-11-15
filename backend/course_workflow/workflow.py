"""Real LangGraph course branch; failures always route to the trace sink."""

import re
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError
from typing_extensions import TypedDict

from .interfaces import Recorder, Retriever, StructuredModel
from .models import ConfigurationError, ModelServiceError
from .prompts import ANSWER_POLICY, ASSESS_POLICY
from .recording import JsonlRecorder
from .schemas import (
    Citation,
    CourseResult,
    EvidenceAssessment,
    GeneratedAnswer,
    Passage,
    QuestionInput,
    RunConfig,
)


class CourseState(TypedDict):
    request: QuestionInput
    run_id: str
    started_at: str
    start_clock: float
    passages: list[Passage]
    assessment: EvidenceAssessment | None
    result: CourseResult | None
    timings_ms: dict[str, float]
    model_calls: list[dict]
    errors: list[dict]


def build_course_graph(
    *,
    retriever: Retriever,
    model: StructuredModel,
    recorder: Recorder,
    config: RunConfig | None = None,
):
    config = config or RunConfig()

    def fail(state, category, message, node):
        request = state["request"]
        state["errors"].append({"node": node, "category": category, "message": message})
        return {
            "result": CourseResult(
                run_id=state["run_id"],
                question=request.question,
                corpus_id=request.corpus_id,
                status="error",
                answer_text=message,
                error_category=category,
            )
        }

    def timed(state, node, start):
        state["timings_ms"][node] = round((perf_counter() - start) * 1000, 3)

    def retrieve(state):
        start = perf_counter()
        try:
            request = state["request"]
            raw = retriever.retrieve(request.question, request.corpus_id, request.retrieval_limit)
            passages = [Passage.model_validate(p) for p in raw]
            if len(passages) > request.retrieval_limit:
                raise ValueError("Retriever exceeded limit")
            if len({p.passage_id for p in passages}) != len(passages):
                raise ValueError("Duplicate passage IDs")
            return {"passages": passages}
        except Exception:
            return fail(
                state,
                "retrieval_error",
                "Course retrieval failed or returned invalid passage metadata.",
                "retrieve",
            )
        finally:
            timed(state, "retrieve", start)

    def call_validated(state, task, policy, payload, schema, validator):
        category = "assessment_validation" if task == "assess" else "citation_validation"
        for attempt in range(1, config.max_attempts + 1):
            start = perf_counter()
            call = {"task": task, "attempt": attempt}
            state["model_calls"].append(call)
            try:
                reply = model.complete(task=task, system=policy, payload=payload, schema=schema)
                call["raw_text"] = reply.text
                if reply.usage is not None:
                    call["usage"] = reply.usage
                if getattr(reply, "transport_attempts", None):
                    call["transport_attempts"] = reply.transport_attempts
                parsed = schema.model_validate_json(reply.text)
                validator(parsed)
                call["validation"] = "valid"
                return parsed, None
            except (ValidationError, ValueError):
                call["validation"] = "invalid"
                state["errors"].append(
                    {
                        "node": task,
                        "category": category,
                        "attempt": attempt,
                        "message": "Invalid structured output.",
                    }
                )
                # Do not reflect raw model text or untrusted validation messages into policy.
                payload = {
                    **payload,
                    "repair": (
                        "Previous output failed validation. Return exactly the required JSON schema. "
                        "Use only supplied unique passage IDs. A sufficient gate needs supporting IDs. "
                        "An answer needs nonempty cited IDs matching all [passage_id] markers exactly."
                    ),
                }
            except ConfigurationError:
                from .models import SETUP_MESSAGE

                call["error_category"] = "configuration_error"
                return None, fail(state, "configuration_error", SETUP_MESSAGE, task)
            except Exception as exc:
                if isinstance(exc, ModelServiceError):
                    call["http_status"] = exc.http_status
                    call["transport_attempts"] = exc.transport_attempts
                message = (
                    str(exc)
                    if isinstance(exc, ModelServiceError)
                    else (
                        "Model request failed. No answer was generated and no fake fallback was used."
                    )
                )
                call["error_category"] = "model_error"
                return None, fail(state, "model_error", message, task)
            finally:
                call["latency_ms"] = round((perf_counter() - start) * 1000, 3)
        return None, fail(
            state,
            category,
            f"Invalid {task} output after {config.max_attempts} bounded attempt(s).",
            task,
        )

    def assess(state):
        start = perf_counter()
        try:
            available = {p.passage_id for p in state["passages"]}

            def validate(value):
                ids = value.supporting_passage_ids
                if len(set(ids)) != len(ids) or not set(ids) <= available:
                    raise ValueError("Unknown or duplicate evidence IDs")
                if value.decision == "sufficient" and (not ids or value.missing_information):
                    raise ValueError("Sufficient requires evidence and no unresolved gaps")
                if value.decision != "sufficient" and not value.missing_information:
                    raise ValueError("Abstention needs missing information")

            assessment, error = call_validated(
                state,
                "assess",
                ASSESS_POLICY,
                {
                    "question": state["request"].question,
                    "passages": [p.model_dump(mode="json") for p in state["passages"]],
                },
                EvidenceAssessment,
                validate,
            )
            return error or {"assessment": assessment}
        finally:
            timed(state, "assess", start)

    def generate(state):
        start = perf_counter()
        try:
            ids = set(state["assessment"].supporting_passage_ids)
            selected = [p for p in state["passages"] if p.passage_id in ids]

            def validate(value):
                cited = value.cited_passage_ids
                markers = set(re.findall(r"\[([^\[\]\n]+)\]", value.answer_text))
                if len(cited) != len(set(cited)) or not set(cited) <= ids:
                    raise ValueError("Citations must use unique selected IDs")
                if markers != set(cited):
                    raise ValueError("Inline citation markers must match structured citations")

            answer, error = call_validated(
                state,
                "generate",
                ANSWER_POLICY,
                {
                    "question": state["request"].question,
                    "passages": [p.model_dump(mode="json") for p in selected],
                },
                GeneratedAnswer,
                validate,
            )
            if error:
                return error
            lookup = {p.passage_id: p for p in selected}
            citations = [
                Citation(**lookup[i].model_dump(exclude={"text"})) for i in answer.cited_passage_ids
            ]
            return {
                "result": CourseResult(
                    run_id=state["run_id"],
                    question=state["request"].question,
                    corpus_id=state["request"].corpus_id,
                    status="answered",
                    answer_text=answer.answer_text,
                    choice=(m.group(1).upper() if (m := re.search(
                        r"^Answer:\s*([A-D])\b", answer.answer_text, re.I
                    )) else None),
                    path="slide",
                    citations=citations,
                )
            }
        finally:
            timed(state, "generate", start)

    def abstain(state):
        start = perf_counter()
        assessment = state["assessment"]
        reason = assessment.decision if assessment else "no_evidence"
        kind = "conflicting" if reason == "conflicting" else "insufficient"
        help_text = (
            "; ".join(assessment.missing_information)
            if assessment
            else ("Relevant course passages or an authoritative course/staff clarification.")
        )
        message = (
            f"The retrieved course materials provide {kind} evidence to answer this "
            f"question. Additional material that would help: {help_text}"
        )
        result = CourseResult(
            run_id=state["run_id"],
            question=state["request"].question,
            corpus_id=state["request"].corpus_id,
            status="abstained",
            answer_text=message,
            abstention_reason=reason,
        )
        timed(state, "abstain", start)
        return {"result": result}

    def record(state):
        start = perf_counter()
        record_data = {
            "schema_version": 1,
            "run_id": state["run_id"],
            "started_at": state["started_at"],
            "question": state["request"].question,
            "corpus_id": state["request"].corpus_id,
            "retrieval_mode": getattr(retriever, "mode", "injected-retriever"),
            "model_mode": getattr(model, "mode", "injected-model"),
            "model_identifier": model.model_id,
            "prompt_version": config.prompt_version,
            "config": {
                **config.model_dump(),
                "retrieval_limit": state["request"].retrieval_limit,
                "timeout_ms": getattr(model, "timeout_ms", None),
                "max_service_attempts": getattr(model, "max_service_attempts", None),
                "service_retry_delays_seconds": getattr(model, "service_retry_delays", None),
                "generation": {"temperature": 0, "max_output_tokens": 4096}
                if getattr(model, "mode", "") == "live-gemini"
                else None,
            },
            "retrieved_passages": [p.model_dump(mode="json") for p in state["passages"]],
            "evidence_assessment": state["assessment"].model_dump(mode="json")
            if state["assessment"]
            else None,
            "selected_evidence_ids": state["assessment"].supporting_passage_ids
            if state["assessment"]
            else [],
            "result": state["result"].model_dump(mode="json"),
            "model_calls": state["model_calls"],
            "errors": state["errors"],
        }
        timed(state, "record", start)
        state["timings_ms"]["total"] = round((perf_counter() - state["start_clock"]) * 1000, 3)
        record_data["timings_ms"] = dict(state["timings_ms"])
        try:
            recorder.write(record_data)
        except Exception:
            return fail(
                state,
                "logging_error",
                "Run persistence failed. This result was not successfully saved.",
                "record",
            )
        return {}

    graph = StateGraph(CourseState)
    for name, node in (
        ("retrieve", retrieve),
        ("assess", assess),
        ("generate", generate),
        ("abstain", abstain),
        ("record", record),
    ):
        graph.add_node(name, node)
    graph.add_edge(START, "retrieve")

    def after_retrieve(state):
        if state["result"]:
            return "record"
        return "assess" if state["passages"] else "abstain"

    def after_assess(state):
        if state["result"]:
            return "record"
        return "generate" if state["assessment"].decision == "sufficient" else "abstain"

    graph.add_conditional_edges(
        "retrieve", after_retrieve, {n: n for n in ("record", "assess", "abstain")}
    )
    graph.add_conditional_edges(
        "assess", after_assess, {n: n for n in ("record", "generate", "abstain")}
    )
    graph.add_edge("generate", "record")
    graph.add_edge("abstain", "record")
    graph.add_edge("record", END)
    return graph.compile()


def run_course_question(
    question: str,
    corpus_id: str,
    *,
    retriever: Retriever,
    model: StructuredModel,
    retrieval_limit: int = 8,
    recorder: Recorder | None = None,
    log_path="runs/course_runs.jsonl",
    config: RunConfig | None = None,
) -> CourseResult:
    """Single-question integration entry point. Dependencies are explicit/injectable."""
    sink = recorder if recorder is not None else JsonlRecorder(log_path)
    start = perf_counter()
    run_id = str(uuid4())
    started_at = datetime.now(UTC).isoformat()
    try:
        request = QuestionInput(
            question=question, corpus_id=corpus_id, retrieval_limit=retrieval_limit
        )
    except ValidationError:
        result = CourseResult(
            run_id=run_id,
            question=str(question),
            corpus_id=str(corpus_id),
            status="error",
            answer_text="Invalid question, corpus ID, or retrieval limit.",
            error_category="input_validation",
        )
        try:
            sink.write(
                {
                    "schema_version": 1,
                    "run_id": run_id,
                    "started_at": started_at,
                    "question": str(question),
                    "corpus_id": str(corpus_id),
                    "result": result.model_dump(mode="json"),
                    "retrieved_passages": [],
                    "evidence_assessment": None,
                    "selected_evidence_ids": [],
                    "model_identifier": model.model_id,
                    "model_mode": getattr(model, "mode", "injected-model"),
                    "prompt_version": (config or RunConfig()).prompt_version,
                    "config": {"retrieval_limit": retrieval_limit},
                    "model_calls": [],
                    "errors": [{"category": "input_validation"}],
                    "timings_ms": {"total": round((perf_counter() - start) * 1000, 3)},
                }
            )
        except Exception:
            result = result.model_copy(
                update={
                    "error_category": "logging_error",
                    "answer_text": "Invalid input; run persistence also failed.",
                }
            )
        return result
    state: CourseState = dict(
        request=request,
        run_id=run_id,
        started_at=started_at,
        start_clock=start,
        passages=[],
        assessment=None,
        result=None,
        timings_ms={},
        model_calls=[],
        errors=[],
    )
    graph = build_course_graph(retriever=retriever, model=model, recorder=sink, config=config)
    final = graph.invoke(state)
    return final["result"]
