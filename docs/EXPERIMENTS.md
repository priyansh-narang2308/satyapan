# Experiment Log

Append-only. Each entry: date, what ran, exact config (git SHA, prompt version, model revision), result, decision.

| Date | Entry |
|---|---|
| 21 Dec | Validators: 22/22 unit tests. GSTIN check digit detects 300/300 random single-character substitutions (tests/test_validators.py). |
| 21 Dec | Generator v1: 6 layouts (T5, T6 held out), 10 scenarios, 7 degradations. Sample split renders correctly (visual check). |
| 21 Dec | **Blocked:** Patram repository gated. Code files return HTTP 403 until the account is approved. Model behaviour not yet observed. |
| 21 Dec | **Bug found by visual audit:** Jinja autoescaping turned the template CSS quotes into `&#39;`, which silently disabled the occlusion blot (`content:''`) and the handwriting font. The first `sample`/`dev` renders had **legible "occluded" values**, so their labels were wrong. Fixed (`css|safe`). Added `tests/test_render_browser.py`, which checks computed styles in Chromium for all 6 layouts. `dev` regenerated; images re-verified by eye. No model had seen the bad images. |
| 21 Dec | Design note: an occluded total is still derivable from the amount in words and the arithmetic. Expected status stays REVIEW_OR_ABSTAIN, because a derived value is not a reading. Satyapan may *suggest* it in REVIEW. |
| 21 Dec | Validation v2: GSTIN check digit agrees with python-stdnum Luhn mod 36 on 20,000/20,000 random inputs and on 2 published examples. Legacy state codes 25 and 28 added after diffing against stdnum's table. |
| 21 Dec | `dev` split (150 docs) generated with exact stratification: scenarios clean 63, missing 13, occlusion 13, handwritten 13, injection 12, words_mismatch 9, invalid_gstin 9, arithmetic 9, wrong_doc 6, blank 3; degradations 75 none + 10–11 per kind. |
| 21 Dec | **Playground cost assumption was wrong.** The first registered call (E4-000, Chat) took the balance from 1,000 to 980 credits. The account's own metadata reports `credit_cost` 20 per chat question, `page_cost` 10 and `stage_cost` 5 (trial tier). The 200-call plan assumed 5 credits per call. Execution was paused after one call. Result: Patram read the supplier GSTIN `32HQLCC7919A1ZS` as `32HQQLCC7919A1ZS` (16 characters, one inserted Q). Our checksum and length check would catch this. |
