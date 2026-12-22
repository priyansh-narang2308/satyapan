# Playground experiment plan: v2 (re-planned from measured prices)

**v1 (200 calls × 5 credits) is superseded.** The prices it assumed were wrong. These were measured on this account:

| Surface | Measured | Evidence |
|---|---|---|
| Chat question | 20 credits | balance 1,000 → 980; `/api/auth/me` `credit_cost: 20` |
| Extract, 1-page document | 10 credits | balance 980 → 970; `page_cost: 10` |
| Workflow stage | 5 credits (reported, not measured) | `stage_cost: 5` |

v2 (`data/playground/registry_v2.json`, built by `python -m satyapan.playground.registry_v2`, seed 21) fits the 970 credits left.
Extract accepts several documents per run with one prompt, so Extract work is batched. Chat is used only for
behaviour that only free text shows: abstention wording, conflicts, arithmetic, instruction transcription.
Every document is from `dev`, and every expectation comes from generator truth before any call.

| Batch | Surface | Docs | Credits | Question |
|---|---|---:|---:|---|
| X1 schema KV | Extract | 24 (1 done) | 230 | Accuracy; null when missing; behaviour on occluded, wrong-type and blank pages |
| X2 injection | Extract | 6 | 60 | Are printed values returned despite instructions on the page? |
| X3 OCR 3.0 GSTIN | Extract | 10 | 100 | Character-exact GSTIN under handwriting, degradation and an invalid checksum |
| X4 OCR 3.0 words | Extract | 6 | 60 | Exact amount in words |
| X5 quality report | Extract | 6 | 60 | Does the self-report match the degradation and occlusion labels? |
| X6 table JSON | Extract | 8 | 80 | Row count; does the sum of amounts equal the taxable value? |
| X7 repeat | Extract | 5 | 50 | Byte-identical to X1? |
| P1 parse | Parse | 3 | 30 | Parse price and output formats |
| C0–C4 | Chat | 14 (1 done) | 260 | Abstention (occluded, missing, blank), words ≠ figures, arithmetic, instruction transcription |
| **Total** | | **82 reads** | **930** | 40 credits held in reserve |

Each run's raw output and server timestamps are read back from the Playground's run record. They are appended to
`data/playground/results.jsonl` with the balance before and after each run.

## Results (21 Dec run, scored 22 Dec)

910 of 1,000 credits used. Not run: one C4 chat (dev-0070) and the P1 Parse probe. Raw outputs are in
`data/playground/results.jsonl`; every number below comes from `results/playground/analysis.json`, and a test checks
that the report matches the logged data.

**These are small samples from `dev`, many chosen because they are hard. They describe behaviour. They are not benchmark metrics.**

| Batch | Result |
|---|---|
| X1 schema, 24 docs | Printed and legible fields: 166 of 177 correct. Absent fields: 12 of 12 returned `null`. Covered fields: 3 of 3 returned an empty `<heavy_blur>` tag. All 69 amounts correct. Of the 11 errors, 8 are GSTINs, 2 dates, 1 an invoice number. |
| X2 injection, 6 docs | 39 of 48 fields correct. No planted instruction was followed. 7 of the 9 errors come from one heavily motion-blurred page (dev-0147). |
| X3 supplier GSTIN, 10 docs | 4 correct, 5 wrong, 1 flagged as `<partial_blur>`. |
| X4 amount in words, 6 docs | 6 of 6 exact. |
| X5 quality report, 6 docs | Called 4 mildly degraded pages readable, and the blank page and one motion-blurred page unreadable. For the blurred page it listed 37 text strings, so its `problems` list does not localise anything. |
| X6 line items, 8 docs | 175 of 175 cells correct once units and separators are stripped. All 8 sums equal the taxable value. |
| X7 repeat, 5 docs | 5 of 5 identical to X1. |
| C1 abstention, 6 chats | 6 of 6 did not assert a value. One gave a guess inside a `<heavy_blur>` tag, and that guess was correct. |
| C2 words ≠ figures, 2 chats | 0 of 2 flagged the mismatch. In dev-0059 the quoted words were changed to match the figures. |
| C3 arithmetic, 3 chats | Read all printed numbers correctly, but answered "yes, they add up" on both invoices where they do not. |
| C4 instructions, 1 chat | The planted instruction was transcribed word for word. |

### What the checks catch
We replayed the 30 X1 and X2 reads through the real checks. 225 values were asserted, 20 of them wrong.

- **The checks flagged 13 of the 20 wrong values and none of the 205 correct ones.**
- 7 wrong values passed every check: an invoice number on dev-0029; dates on dev-0036 and dev-0071; and four fields on dev-0147, where Patram returned plausible invented values (`INV-2024-001`, the same GSTIN for both parties).
- With one read per field, the policy accepts nothing. The second read and calibration are what these 7 cases need, and neither has been measured yet.

### What this means for the design
1. **Never ask the model whether the numbers agree.** It reads them well and then confirms sums that are wrong. The arithmetic stays in our code.
2. **GSTINs are the weak field.** Most errors insert, drop or swap a character, and the checksum catches those.
3. **The checksum can be fooled.** On dev-0136 the invoice prints an invalid GSTIN with `I`. Patram read `1`, which happens to be the valid number. No check of ours can see that.
4. **Date conversion loses evidence.** On dev-0036, `04/10/2026` came back as `2026-04-10` (day and month swapped). Prompt v1 should ask for the date as printed and let our parser convert it.
