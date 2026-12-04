# Final selected question set

The final shared-model comparison uses **182 MCQs**:

| Category | Questions |
| --- | ---: |
| Conceptual MCQs | 111 |
| Computational MCQs | 56 |
| Additional-topic MCQs | 15 |

`questions.json` contains the exact selected question text and public options.
`answer_keys.json` contains the original answer letters and available gold source
annotations for offline scoring. Keep answer keys and gold annotations out of
agent inputs. Join these files by `(dataset, id)`.

The selection is frozen from `selected_questions` in the November 30 presentation
metadata; its source commit and SHA-256 hashes are recorded in `manifest.json`.
Question wording, option ordering and original answer keys are preserved from
`eval/permuted_bank.json` (167 questions) and `eval/extra_out_of_slides.json`
(15 questions). This package does not revise or independently adjudicate keys.
No open-ended questions are included.

These are the same questions compared across Gemini, MiniMax and GPT-4o-mini.
The practice bank used web-disabled profiles. On the additional-topic set,
Gemini/MiniMax had optional web access and GPT-4o-mini had web disabled.
Historical scores therefore reflect differing tool access and runtime budgets.
