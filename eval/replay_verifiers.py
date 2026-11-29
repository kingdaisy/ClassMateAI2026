"""Score frozen candidate/evidence records with either production verifier, excluding labels."""

import argparse
import hashlib
import json
import time
from pathlib import Path

from course_workflow.verification import VerificationError, verify_answer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--verifier", choices=["minicheck", "deepeval"], required=True)
    parser.add_argument("--previous", nargs="+", type=Path, default=[])
    parser.add_argument("--retry-errors", action="store_true")
    parser.add_argument(
        "--warmup", action="store_true", help="Load MiniCheck before timing the first candidate"
    )
    args = parser.parse_args()
    digest = hashlib.sha256(args.cases.read_bytes()).hexdigest()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    completed = set()
    for path in args.previous:
        for line in path.read_text(encoding="utf-8").splitlines():
            previous = json.loads(line)
            if previous["cases_sha256"] != digest or previous["verifier"] != args.verifier:
                parser.error("Previous run has different inputs or verifier")
            if not args.retry_errors or previous["decision"] != "error":
                completed.add(previous["id"])
    if args.verifier == "deepeval":
        from course_workflow.models import create_live_model

        model = create_live_model("groq")
    else:
        from course_workflow.minicheck_verifier import load_model, verify_minicheck

        if args.warmup:
            started = time.monotonic()
            load_model()
            print(f"MiniCheck startup: {time.monotonic() - started:.2f}s", flush=True)

    with args.out.open("x", encoding="utf-8") as stream:
        for item in cases:
            if item["id"] in completed:
                continue
            calls = []

            def call(task, system, payload, schema, calls=calls):
                kwargs = {"task": task, "system": system, "payload": payload, "schema": schema}
                model.before_call(**kwargs)
                entry = {"task": task}
                calls.append(entry)
                try:
                    reply = model.complete(**kwargs)
                    entry["usage"] = reply.usage
                    return schema.model_validate_json(reply.text)
                except Exception as exc:
                    entry.update(
                        error=type(exc).__name__,
                        http_status=getattr(exc, "http_status", None),
                    )
                    if getattr(exc, "provider_error_code", None):
                        entry["provider_error_code"] = exc.provider_error_code
                    raise

            started = time.monotonic()
            row = {
                "id": item["id"],
                "verifier": args.verifier,
                "cases_sha256": digest,
                "calls": calls,
            }
            try:
                common = {k: item[k] for k in ("answer", "evidence", "choice", "options")}
                if args.verifier == "deepeval":
                    report = verify_answer(
                        **common,
                        question=item["question"],
                        threshold=1.0,
                        model_id=model.model_id,
                        call=call,
                    )
                else:
                    report = verify_minicheck(
                        **common, claims=item["claims"], question=item["question"]
                    )
                row.update(report=report, decision=report["status"])
            except (VerificationError, TimeoutError) as exc:
                row.update(decision="error", error=type(exc).__name__)
            row["seconds"] = time.monotonic() - started
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            print(row["id"], row["decision"], flush=True)
            if any(c.get("http_status") in {401, 403, 429} for c in calls):
                break


if __name__ == "__main__":
    main()
