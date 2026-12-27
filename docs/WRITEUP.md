# Satyapan: zero silent errors on GST invoices

**Track 3, Zero silent errors** · Reader: Patram 1.5 (`bharatgenai/Patram1.5-7B`, pinned revision `02bef1fe`)

[Code](https://github.com/priyansh-narang2308/satyapan) · [Online review desk](https://priyansh2308-satyapan.static.hf.space) · [Demo film](https://youtu.be/c8v992e_H70)

> **Status, 27 December.** On 400 new invoices, Satyapan accepted 1,250 values and **none was unsafe**. With 95% confidence, at most 0.75% of invoices like these contain a wrongly accepted value, which meets our 1% target. This was the second attempt: the first, with looser rules, let 2 wrong values through and missed the target.

## The problem

Small businesses type purchase invoices into their books to claim input tax credit. One wrong character in a GSTIN, or one wrong digit in a total, can put a claim against the wrong supplier or for the wrong amount. A document model can do the typing, but its mistakes look exactly like its correct answers. If a person must recheck every field to find the few wrong ones, little work is saved.

Satyapan ("verification") returns each of eight fields as **ACCEPT**, **SEND_FOR_REVIEW** or **ABSTAIN**, with the evidence behind it. The aim is to accept as many fields as possible while at most 1% of invoices contain a wrongly accepted one.

## How it works

Patram does all the reading. Ordinary code decides how far to trust it.

1. **Read each fact more than once.** Patram extracts the whole invoice as JSON, then reads each field again on its own with an OCR 3.0 prompt. Fields still in doubt are read again on enlarged halves of the page.
2. **Listen when Patram is unsure.** Its "I don't know", best guesses and `<illegible_partial>` tags are kept as evidence. A best guess is shown to the reviewer and never accepted.
3. **Check what an invoice says twice.** A GSTIN carries a check digit. Taxable value plus tax must equal the total, line items must add up, and the amount in words must match the figures. The 11 checks make no model calls.
4. **Decide by fixed rules.** A field is accepted only if the page is titled as an invoice, at least two readings agree, none disagrees or expresses doubt, and no check on it fails. The three amounts are accepted only together. Invoice number, date and place of supply always go to a person, because nothing on the page can confirm them.

One pilot invoice shows why reading twice is not enough. Two of three reads turned a letter O in the buyer's GSTIN into a zero. Their check digit failed, and Satyapan suggested the one read that passed. The same invoice prints ₹76,700.00 in figures but "Twenty Six Thousand Seven Hundred" in words. Every read of the total was correct, yet the invoice contradicts itself, so a person has to decide.

**Working around Patram's limits.** We asked Patram whether the amount in words matched the figures on 8 development invoices. It copied both exactly every time and said yes every time, but on 4 they differ. So we never ask it whether numbers agree. It also called 7 of 12 calibration documents that were not tax invoices "tax invoices", while transcribing their titles correctly, so we judge the title. Finally, we process each page image once and reuse it for every question: identical text on all 358 pilot answers, 3.8 times faster.

## Evaluation

All invoices are synthetic, with known answers: six layouts, seven kinds of image damage and ten scenarios, including covered fields, wrong arithmetic, invalid GSTINs, wrong document types and planted instructions.

| Set | Size | Purpose | State |
|---|---|---|---|
| Development | 150 | Prompts and early rules; the pilot used 20 | Done |
| Calibration | 300 | Choose the final rules | Done |
| Certification, first attempt | 400 | Test the first frozen rules once | Not passed |
| Certification, second attempt | 400 | Test the stricter rules once | **Passed** |
| Stress | 140 | Difficult cases only | Done |
| Held-out layouts | 250 | Two unseen layouts | Done, **1 unsafe value** |
| CORD receipts | 100 | Real receipts from a public dataset | Done, **9 unsafe values** |

We count **invoices with at least one wrongly accepted field**, because errors on one page are related, and report a one-sided 95% upper bound. Claiming 1% needs at least 299 invoices with no such error. One unsafe invoice in 400 is enough to miss it, and we then report the bound we got. The review desk accepts nothing automatically unless the current rules have passed.

**What changed.** We first registered a statistical risk model. On calibration it could accept nothing, so we replaced it with fixed rules before Patram read any certification invoice. After the first certification failed, we made those rules stricter. The protocol dates and explains both changes, and the runner refuses to score a used set with new rules.

## Results so far

**Second certification: 400 new invoices, 2,000 values** in the five fields Satyapan may accept. **Stress test: 140 difficult documents, 700 values**; 85% have image damage and a third use unseen layouts. A value is unsafe if it is wrong, or if the invoice needed a person, for example because its own figures contradict each other. All systems use the same stored Patram answers.

| System | Certification: accepted | Unsafe | Stress: accepted | Unsafe |
|---|---|---|---|---|
| One Patram answer, respecting "I don't know" | 1,905 | 300 | 637 | 166 |
| Two answers agree | 1,695 | 207 | 500 | 89 |
| Satyapan without the cross-checks | 1,354 | 56 | 319 | 17 |
| **Satyapan** | **1,250** | **0** | **265** | **0** |

No unsafe invoice in 400 gives an upper bound of 0.75% at 95% confidence, and 0.92% at 97.5%, which we report because it was a second try. Patram's 1,250 most confident answers would have included 142 unsafe values.

**The first attempt failed, and shaped the rules.** It accepted 1,347 values and 2 were wrong, a bound of 1.57%. On a tilted page, all three answers gave the grand total as the taxable value and the tax was read as 0, so the sum still added up. On a blurred page, the tax was read as 11.25 instead of 11.26, and our check allowed 2 paise. Now one doubtful amount holds all three, tax must equal its parts to the paisa, and an amount needs a check that passed.

## Where it fails

- **New layouts cost it most of its usefulness.** On 250 invoices in two unseen layouts it accepted only 259 of 1,250 values, and 1 was unsafe (0.4% of invoices, bound 1.9%). One Patram answer gave 209 unsafe. The main cause: Patram often gave the seller's name, printed above a small "TAX INVOICE", as the page title, so the whole page was held.
- **It is not safe on receipts.** On 100 real photographed receipts, with the GST rules unchanged, it accepted 163 of 295 values and 9 were unsafe, on 8 receipts. One Patram answer gave 54 unsafe, and two that agree 17. Once, the cash paid was read as the total and the change as a service charge, so the sum balanced. Mostly, Patram filled in an amount the receipt does not name. Receipts repeat less, and our strictest amount rules cover only GST fields.
- **GSTINs are Patram's weak field.** They account for 129 of its 186 misreadings of printed, legible values when it read whole invoices in the second certification.
- **It is cautious.** It accepted 63% of the values in its five fields, but only 39% counting all eight, because number, date and place of supply always go to a person. In the second certification, 401 correct values among the 2,000 were not accepted. On motion-blurred pages it accepted 31 of 145 values, against 657 of 1,000 on undamaged ones. In the stress test it accepted 38% of values, and 3 of 85 under motion blur.
- **Some errors pass every check.** In a small Playground sample with one read per field, the checks caught 13 of 20 wrong values. The others included plausible invented values on a badly blurred page.
- **A check digit can be fooled.** One invoice prints an invalid GSTIN with an I. Patram read it as a 1, which happens to make it valid. The unsafe value on the new layouts was the same: an O read as a zero.
- **Planted instructions can go unnoticed.** Patram reported 22 of 33 in the second certification and 10 of 20 in the stress test. Satyapan accepted no value that one asked for.
- **Synthetic invoices are not real ones.** The receipts are the only real documents we tested, and a valid check digit does not show that a GSTIN is registered.

## Next steps

Read page titles more reliably, and treat O and 0, or I and 1, in a GSTIN as doubt. Both need new test invoices. Then test on real invoices shared with permission by an accounting firm.

**Reproduce it.** Patram's answers for every scored set are stored in the repository, so the results can be recomputed without a GPU. The README gives the commands. `bash scripts/run_evaluation.sh` repeats the full evaluation. The README also covers checking your own invoice.
