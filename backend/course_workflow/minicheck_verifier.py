"""Local MiniCheck-Flan-T5-Large with claim-specific evidence and arithmetic checks."""

import math
import os
import re
from functools import lru_cache
from pathlib import Path

from .agent_tools import calculate
from .verification import VerificationError

MODEL_ID = "lytang/MiniCheck-Flan-T5-Large"
REVISION = "96eafd01cee2d16cf81aaa2fb226b14f422a37b3"
THRESHOLD = 0.5
MAX_TOKENS = 2048
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
EQUATION = re.compile(rf"\s*([0-9.eE +*/()%\-]+?)\s*=\s*({NUMBER})\s*\Z")


def render_claims(claims, choice=None):
    if not claims:
        raise ValueError("A submission requires at least one cited claim")
    citation_ids = {pid for claim in claims for pid in claim["evidence_ids"]}
    sentences = []
    for claim in claims:
        text = claim["text"].strip()
        ids = claim["evidence_ids"]
        if not text or not ids or len(ids) != len(set(ids)):
            raise ValueError("Each claim needs text and unique citation IDs")
        if any(f"[{pid}]" in text for pid in citation_ids):
            raise ValueError("Put citation IDs in evidence_ids and plain prose in text")
        sentences.append(" ".join([text, *(f"[{pid}]" for pid in ids)]))
    return (f"Answer: {choice}. " if choice else "") + " ".join(sentences)


@lru_cache(maxsize=1)
def load_model():
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    project_copy = Path(__file__).resolve().parents[2] / "output" / "minicheck-flan"
    directory = os.environ.get("MINICHECK_MODEL_DIR") or (
        project_copy if project_copy.is_dir() else MODEL_ID
    )
    kwargs = {"local_files_only": True, "revision": REVISION}
    tokenizer = AutoTokenizer.from_pretrained(directory, **kwargs)
    model = AutoModelForSeq2SeqLM.from_pretrained(directory, **kwargs)
    model.to("cuda" if torch.cuda.is_available() else "cpu").eval()
    return tokenizer, model


def support_score(document, claim):
    """Score all evidence windows, preserving the complete claim in every window."""
    import torch

    tokenizer, model = load_model()
    # Tokenize the prefix with the document. T5 encodes a trailing standalone
    # space as an extra token when the prefix is tokenized in isolation.
    prefix = tokenizer("predict:", add_special_tokens=False).input_ids
    encoded = tokenizer("predict: " + document, add_special_tokens=False, verbose=False).input_ids
    doc = encoded[len(prefix) :]
    suffix = tokenizer(
        tokenizer.eos_token + claim, add_special_tokens=True, verbose=False
    ).input_ids
    width = MAX_TOKENS - len(prefix) - len(suffix)
    if width < 32 or not doc:
        raise VerificationError("Claim or evidence exceeds usable model input")
    scores = []
    for start in range(0, len(doc), width - min(128, width // 4)):
        ids = prefix + doc[start : start + width] + suffix
        tokens = torch.tensor([ids], device=model.device)
        with torch.inference_mode():
            output = model(input_ids=tokens, decoder_input_ids=tokens.new_zeros((1, 1)))
            logits = output.logits[0, 0, [3, 209]].float()
            scores.append(torch.softmax(logits, dim=0)[1].item())
        if start + width >= len(doc):
            break
    if not all(math.isfinite(x) and 0 <= x <= 1 for x in scores):
        raise VerificationError("Invalid MiniCheck score")
    return max(scores)


def verify_minicheck(*, question, answer, evidence, claims, choice=None, options=None):
    """Only the evidence attached to a claim is available when checking that claim."""
    if answer != render_claims(claims, choice):
        raise VerificationError("Displayed answer differs from cited claims")
    sources = {p["passage_id"]: p["text"] for p in evidence}
    ids = list(dict.fromkeys(pid for claim in claims for pid in claim["evidence_ids"]))
    if set(ids) != set(sources) or not all(sources[pid].strip() for pid in ids):
        raise VerificationError("Missing or mismatched cited evidence")
    if (options and choice not in options) or (choice and not options):
        raise VerificationError("Selected option must come from the question")
    checks = []

    def check(text, cited_ids, kind):
        document = "\n\n".join(sources[pid] for pid in cited_ids)
        probability = support_score(document, text)
        return {
            "kind": kind,
            "text": text,
            "evidence_ids": list(cited_ids),
            "support_probability": probability,
            "accepted": probability >= THRESHOLD,
        }

    equation_results = []
    try:
        for claim in claims:
            text = claim["text"].strip()
            result = check(text, claim["evidence_ids"], "claim")
            match = EQUATION.fullmatch(text)
            if match:
                try:
                    result["arithmetic_correct"] = math.isclose(
                        calculate(match[1].strip()), float(match[2]), rel_tol=1e-9, abs_tol=1e-12
                    )
                except (ArithmeticError, ValueError, SyntaxError):
                    result["arithmetic_correct"] = False
                result["accepted"] &= result["arithmetic_correct"]
                equation_results.append(float(match[2]))
            checks.append(result)
        if options:
            option = options[choice].strip()
            if re.fullmatch(NUMBER, option) and equation_results:
                matches = math.isclose(
                    float(option), equation_results[-1], rel_tol=1e-9, abs_tol=1e-12
                )
                checks.append(
                    {
                        "kind": "selected_option",
                        "text": option,
                        "matches_last_equation": matches,
                        "accepted": matches,
                    }
                )
            else:
                checks.append(
                    check(
                        f"{question}\nAnswer: {option}",
                        claims[0]["evidence_ids"],
                        "selected_option",
                    )
                )
    except (VerificationError, TimeoutError):
        raise
    except Exception as exc:
        raise VerificationError(f"Local MiniCheck inference failed ({type(exc).__name__})") from exc
    accepted = all(item["accepted"] for item in checks)
    failed = [item["text"] for item in checks if not item["accepted"]]
    return {
        "method": "minicheck-flan-t5-large",
        "model": MODEL_ID,
        "revision": REVISION,
        "status": "passed" if accepted else "rejected",
        "accepted": accepted,
        "threshold": THRESHOLD,
        "evidence_scope": "per_claim_citations",
        "evidence_ids": ids,
        "claims": checks,
        "feedback": (
            "All checks passed."
            if accepted
            else "Revise these unsupported or inconsistent statements, obtain evidence, or abstain: "
            + " | ".join(failed)
        ),
    }
