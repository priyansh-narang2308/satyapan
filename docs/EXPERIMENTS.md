# Experiment Log

Append-only. Each entry: date, what ran, exact config (git SHA, prompt version, model revision), result, decision.

| Date | Entry |
|---|---|
| 21 Dec | Validators: 22/22 unit tests. GSTIN check digit detects 300/300 random single-character substitutions (tests/test_validators.py). |
| 21 Dec | Generator v1: 6 layouts (T5, T6 held out), 10 scenarios, 7 degradations. Sample split renders correctly (visual check). |
| 21 Dec | **Blocked:** Patram repository gated. Code files return HTTP 403 until the account is approved. Model behaviour not yet observed. |
