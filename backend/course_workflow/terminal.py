"""Interactive terminal UI over the existing course-only graph; no chat memory."""

from pathlib import Path

from .fixtures import FixtureRetriever
from .interfaces import StructuredModel
from .workflow import run_course_question

HELP = (
    "Type a question and press Enter. Each question runs independently.\n"
    "Commands: /sources lists supplied pages; /help shows help; /quit exits."
)


def run_terminal(
    *,
    retriever: FixtureRetriever,
    model: StructuredModel,
    corpus_id: str,
    retrieval_limit: int,
    log_path: str | Path,
) -> int:
    supplied = retriever.passages[:retrieval_limit]
    print("CSCI 566 — Part 2 course-question terminal")
    print(f"Model: {model.mode} ({model.model_id})")
    print(
        f"Evidence: {len(supplied)} prepared fixture pages per question. "
        "This is not genuine retrieval or the full course corpus."
    )
    if model.mode == "fake":
        print(
            "OFFLINE: decisions are scripted; output is a plumbing demo, not a live Gemini answer."
        )
    print(HELP)
    print(f"Trace: {Path(log_path).resolve()}\n")
    had_error = False
    while True:
        try:
            question = input("Question> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession ended.")
            break
        if not question:
            continue
        command = question.casefold()
        if command in ("/quit", "/exit", "quit", "exit"):
            print("Session ended.")
            break
        if command == "/help":
            print(HELP)
            continue
        if command == "/sources":
            for passage in supplied:
                locator = (
                    f"page {passage.page_number}" if passage.page_number else passage.source_locator
                )
                print(f"[{passage.passage_id}] {passage.source_filename} — {locator}")
            continue
        if question.startswith("/"):
            print("Unknown terminal command. Type /help for options.")
            continue
        print("Running course workflow: retrieve → assess → answer/abstain → record…", flush=True)
        try:
            result = run_course_question(
                question,
                corpus_id,
                retriever=retriever,
                model=model,
                retrieval_limit=retrieval_limit,
                log_path=log_path,
            )
        except KeyboardInterrupt:
            print("\nInterrupted the current question. Session ended.")
            return 130
        print(f"\nStatus: {result.status.upper()}")
        print(result.answer_text)
        if result.citations:
            print("\nSources:")
            for citation in result.citations:
                locator = (
                    f"page {citation.page_number}"
                    if citation.page_number
                    else citation.source_locator
                )
                print(f"  [{citation.passage_id}] {citation.source_filename} — {locator}")
        if result.error_category:
            print(f"Error category: {result.error_category}")
        if result.abstention_reason:
            print(f"Abstention reason: {result.abstention_reason}")
        print(f"Run ID: {result.run_id}\n")
        had_error = had_error or result.status == "error"
        if result.error_category in ("configuration_error", "logging_error"):
            print("Resolve the setup or logging error above, then restart this command.")
            break
    return 1 if had_error else 0
