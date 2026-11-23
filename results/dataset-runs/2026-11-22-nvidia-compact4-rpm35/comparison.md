# Compact four-case comparison at 35 RPM

Same four questions, corpus, frozen agent, budgets and sequential execution. Client limits: 35 RPM, 16,000 TPM, 1,000 RPD. Shared usage counters were preserved.

| Model | Answers delivered | Total wall time | API time / case | Calls / requests | Reported tokens | HTTP 429 |
|---|---:|---:|---:|---:|---:|---:|
| nvidia-minimax-flash | 4/4 | 5.71 min | 35.4 s | 14 / 15 | 44,801 | 1 |
| nvidia-bolt | 2/4 | 13.40 min | 22.1 s | 30 / 30 | 119,602 | 0 |

MiniMax: no submission-format, reviewer or response-schema rejections; one HTTP 429 recovered on retry. Bolt: two budget-exhausted cases, six reviewer rejections and one submission validation rejection. On coe001, the reviewer repeatedly claimed the answer was supported while returning blocking_issues=["false"], which is a nonempty blocker list.

Recommendation: test MiniMax Flash next on the full course12 set before considering replacement of Super. Bolt has fast individual requests but used 2.67 times as many tokens and took 2.35 times as long end to end here. These four cases measure delivery and efficiency; semantic accuracy remains unrated. No further inference calls were made after the user requested stopping Bolt; it had already completed.

Historical Super matched-four reference averaged 17.8 API seconds per case; it was run at another time and is not a fresh 35-RPM control.

The account UI displayed "Up to 40 rpm", not a guaranteed per-model quota. MiniMax returned a 429 despite local admission. Raising local RPM does not remove the 16,000-TPM guard or provider-side throttling.
