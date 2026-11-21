"""An offline stand-in that drives the agent loop without a model service.

This is NOT a model and it does not reason. It emits a fixed
search_course -> submit_answer script so that the controller, the tool
dispatch, the citation validator and the recorded trace can be exercised
without network access, an API key or quota. Nothing it produces is a
measurement: it never reads the evidence it cites and it accepts every
submission it is asked to review.

Use it to develop and to check plumbing. Runs made with it carry
``model_identifier = "scripted-offline-not-a-model"`` so they can be
filtered out of any scored result.
"""

import json

from .interfaces import ModelReply

MARKER = "scripted-offline-not-a-model"
_CLAIM = "This run used an offline stand-in and did not evaluate the cited evidence."


class ScriptedOfflineModel:
    mode = "scripted-offline"
    model_id = MARKER

    def __init__(self, *, search_limit: int = 5):
        self.search_limit = search_limit
        self.calls: list[str] = []

    def complete(self, *, task, system, payload, schema):
        self.calls.append(task)

        if task == "submission_review":
            return ModelReply(
                text=json.dumps(
                    {
                        "addresses_original_question": True,
                        "claims_supported": True,
                        "contradictions_and_uncertainties_handled": True,
                        "course_authority_respected": True,
                        "feedback": "Offline stand-in accepted without judging support.",
                    }
                )
            )

        question = payload.get("original_question", "")
        parts = [question[:200]] if question else []
        registry = payload.get("evidence_registry") or []

        if not registry:
            return self._action(
                "search_course",
                {"query": question or "course", "limit": self.search_limit},
                "Offline stand-in: one course search.",
                parts,
            )

        pid = registry[0]["passage_id"]
        answer = f"{_CLAIM} [{pid}]"
        return self._action(
            "submit_answer",
            {
                "answer_text": answer,
                "cited_passage_ids": [pid],
                "choice": None,
                "claims": [{"text": _CLAIM, "evidence_ids": [pid]}],
            },
            "Offline stand-in: submit citing the first collected passage.",
            parts,
        )

    @staticmethod
    def _action(name, arguments, summary, parts):
        return ModelReply(
            text=json.dumps(
                {
                    "action": name,
                    "arguments": arguments,
                    "summary": summary,
                    "question_parts": parts,
                }
            )
        )
