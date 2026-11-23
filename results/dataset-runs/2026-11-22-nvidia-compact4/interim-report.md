# Interim NVIDIA compact4 findings

Snapshot UTC: 2026-11-23T02:05:59.498005+00:00

Four selected course12 cases per model. Counts below include saved outcomes; running and queued cases remain explicit. API time excludes client pacing.

| Model | Saved / designated | Answered | Errors | API seconds, saved cases | Pacing seconds, saved cases |
|---|---:|---:|---:|---:|---:|
| nvidia-lightning | 4/4 | 1 | 3 | 354.1 | 376.5 |
| nvidia-bolt | 1/4 | 1 | 0 | 9.9 | 35.1 |
| nvidia-minimax-flash | 0/4 | 0 | 0 | 0.0 | 0.0 |

Provisional recommendation: retain Super for the current NVIDIA agent; MiniMax is the next unmeasured challenger. Lightning struggled with the current output/timeout budget. Bolt is promising on its first returned answer but its numerical case has required repeated model turns; no reliable ranking yet.

Historical matching Super reference: 4/4 answered, 71.0 seconds total API time (17.8 seconds/question). Different time/provider load; not a new same-batch control.

Logged-in account display: Up to 40 rpm on all three pages. Model/traffic variability warning; no TPM ceiling displayed. Pilot local caps remain 10 RPM / 16,000 TPM. No default or rate-limit setting has been changed.

These are operational observations, not independently graded semantic accuracy.
