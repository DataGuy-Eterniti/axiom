
## EXP-003 — Live repair generation

Date: 2026-12-06
Model: Qwen/Qwen3.5-4B
Dataset: Synthetic percentage-calculation defect
Outcome: Generation succeeded; proposal validation failed
Failure: JSONDecodeError caused by multiple JSON objects
Prompt tokens: 425
Completion tokens: 267
Total tokens: 692
Elapsed time: 4.5534266 seconds
TTFT: 380.305411 ms
TPOT: 10.421067 ms
Reported API credit units: 54
Dollar cost: Unverified

Interpretation:
The strict parser prevented an ambiguous response from
becoming an executable repair proposal. Structured output
constraints should be investigated without relaxing
downstream safety checks.

Raw evidence: results/raw/EXP-003_attempt-01.json

