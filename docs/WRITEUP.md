# Satyapan: zero silent errors on GST invoices

**Track 3, Zero silent errors** · Reader: Patram 1.5 (`bharatgenai/Patram1.5-7B`, pinned revision `02bef1fe`)

[Code](https://github.com/priyansh-narang2308/satyapan) · [Online review desk](https://priyansh2308-satyapan.static.hf.space) · [Demo film](https://youtu.be/c8v992e_H70)

> **Status, 24 December.** On 400 unseen invoices, Satyapan accepted 1,347 values and 2 were wrong. **That missed our 1% target:** the 95% upper bound is 1.57% of invoices. We made the rules stricter, froze them again, and Patram is now reading 400 new invoices for a second and separate test, which has not been scored.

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

**Working around Patram's limits.** In the Playground, Patram read every number correctly on two invoices whose sums were wrong, then said they added up. So we never ask it whether numbers agree. It also called 7 of 12 calibration documents that were not tax invoices "tax invoices", while transcribing their titles correctly, so we judge the title. Finally, we process each page image once and reuse it for every question: identical text on all 358 pilot answers, 3.8 times faster.

## Evaluation

All invoices are synthetic, with known answers: six layouts, seven kinds of image damage and ten scenarios, including covered fields, wrong arithmetic, invalid GSTINs, wrong document types and planted instructions.

| Set | Size | Purpose | State |
|---|---|---|---|
| Development | 150 | Prompts and early rules; the pilot used 20 | Done |
| Calibration | 300 | Choose the final rules | Done |
| Certification, first attempt | 400 | Test the first frozen rules once | Not passed |
| Certification, second attempt | 400 | Test the stricter rules once | Being read |
| Held-out layouts / Stress | 250 / 140 | Two unseen layouts / difficult cases only | Not run |
| CORD receipts | 100 | Real receipts from a public dataset | Not run |

We count **invoices with at least one wrongly accepted field**, because errors on one page are related, and report a one-sided 95% upper bound. Claiming 1% needs at least 299 invoices with no such error. One unsafe invoice in 400 is enough to miss it, and we then report the bound we got. Until certification passes, the review desk accepts nothing automatically.

**What changed.** We first registered a statistical risk model. On calibration it could accept nothing, so we replaced it with fixed rules before Patram read any certification invoice. After the first certification failed, we made those rules stricter. The protocol dates and explains both changes, and the runner refuses to score a used set with new rules.

## Results so far

**First certification: 400 unseen invoices, 2,000 values** in the five fields Satyapan may accept. A value is unsafe if it is wrong, or if the invoice needed a person, for example because its own figures contradict each other. All systems use the same stored Patram answers.

| System | Values accepted | Unsafe | Invoices affected |
|---|---|---|---|
| One Patram answer, respecting "I don't know" | 1,906 | 330 | 185 |
| Two answers agree | 1,662 | 204 | 133 |
| Satyapan without the cross-checks | 1,484 | 69 | 66 |
| **Satyapan** | **1,347** | **2** | **2** |

**The two mistakes.** On a tilted page, all three answers gave the grand total as the taxable value and the tax was read as 0, so the sum still added up. On a blurred page, the tax was read as 11.25 instead of 11.26, and our check allowed 2 paise.

**The stricter rules.** One doubtful amount now holds all three, tax must equal its parts to the paisa, and an amount needs a check that passed. They accept 910 values on calibration and 1,229 on the first certification set, none unsafe. **They were chosen on those invoices, so this is not evidence for new ones.** Only the second attempt can show that. As it is a second try, we will also report it at 97.5% confidence.

## Where it fails

- **GSTINs are Patram's weak field.** They account for 125 of its 198 misreadings of printed, legible values when it read whole invoices in the first certification.
- **It is cautious.** In the first certification, 283 correct values among the 2,000 were not accepted. On motion-blurred pages it accepted 35 of 145 values, against 739 of 1,000 on undamaged ones. The stricter rules accept about 9% fewer.
- **Some errors pass every check.** In a small Playground sample with one read per field, the checks caught 13 of 20 wrong values. The others included plausible invented values on a badly blurred page.
- **A check digit can be fooled.** One invoice prints an invalid GSTIN with an I. Patram read it as a 1, which happens to make it valid.
- **Planted instructions can go unnoticed.** Patram reported 30 of the 33 in the first certification, with one false alarm. Satyapan accepted no value that one asked for.
- **Synthetic invoices are not real ones.** We have not tested on real scanned invoices, and a valid check digit does not show that a GSTIN is registered.

## Next steps

Score the second certification once, then run the held-out layouts, stress set and CORD receipts. After that, test on real invoices shared with permission by an accounting firm.

**Reproduce it.** Patram's answers for the pilot, calibration and first certification are stored in the repository, so the results can be recomputed without a GPU. The README gives the commands. `bash scripts/run_evaluation.sh` runs the full evaluation and stops at the first set that has not been read yet. The README also covers checking your own invoice.
