# Satyapan: zero silent errors on GST invoices

**Track 3, Zero silent errors** · Reader: Patram 1.5 (`bharatgenai/Patram1.5-7B`, pinned revision `02bef1fe`)

> **Draft, 22 Dec.** Calibration is running. The certified error rate, the held-out layouts and the stress set have not been measured. The only figures below come from a 20-invoice pilot and small Playground samples.

## The problem

Small businesses and their accountants type purchase invoices into their books to claim input tax credit. One wrong character in a GSTIN, or one wrong digit in a total, can put a claim against the wrong supplier or for the wrong amount. A document model can do the typing, but its mistakes look exactly like its correct answers. If someone has to recheck every field to find the few wrong ones, little work is saved.

Satyapan ("verification") returns each of eight fields as **ACCEPT**, **SEND_FOR_REVIEW** or **ABSTAIN**, with the evidence behind it. The goal is to accept most fields automatically while keeping the share of invoices with any wrongly accepted field below a limit we can prove.

## How it works

Patram does all the reading. Our code decides how far to trust it.

1. **Read each fact more than once.** Patram extracts the whole invoice as JSON, then reads each field again on its own with an OCR 3.0 prompt. Fields still in doubt are read a third time on enlarged halves of the page.
2. **Listen when Patram is unsure.** Its "I don't know", its best guesses and its `<illegible_partial>` tags are kept as evidence. A guess is shown to the reviewer and never accepted.
3. **Check what an invoice says twice.** A GSTIN carries a check digit. Taxable value plus tax must equal the total, line items must add up, and the amount in words must match the figures. These checks are ordinary code and cost no model calls.
4. **Decide.** Any failed check, disagreement or abstention sends the field to a person. For the rest, a small logistic model estimates the risk of error, and only fields below a frozen threshold are accepted. Until that threshold is calibrated, nothing is accepted.

One pilot invoice shows why reading twice is not enough. Two of three reads turned a letter O in the buyer's GSTIN into a zero. The check digit failed, and Satyapan suggested the one read that passed. The same invoice prints ₹76,700.00 in figures but "Twenty Six Thousand Seven Hundred" in words. Every read of the total was correct, yet the invoice contradicts itself, so a person has to decide.

**Working around Patram's limits.** In the Playground, Patram read every number correctly on two invoices whose sums were wrong, then said they added up. On another it changed the amount in words to match the figures. So we never ask it whether numbers agree. We also compute each page image once and reuse it for every question. That gave identical text on all 358 pilot answers and was 3.8 times faster.

## Evaluation

The protocol was fixed before any calibration data existed, and every later change is logged. We generated GST invoices with known answers: six layouts, seven kinds of image damage and ten scenarios, including covered fields, wrong arithmetic, invalid GSTINs, wrong document types and planted instructions. No real taxpayer data is used.

| Split | Invoices | Purpose |
|---|---|---|
| Development | 150 | Prompts and rules; the pilot used 20 of these |
| Calibration | 300 | Fit the risk model and choose the threshold |
| Certification | 400 | Test the frozen system once |
| Held-out layouts | 250 | Two layouts absent from the three splits above |
| Stress | 140 | Difficult scenarios only, mostly damaged images |

We count **invoices with at least one wrongly accepted field**, because errors on one page are related. We report a one-sided 95% upper bound. Claiming 1% needs at least 299 invoices with no such error, and if we miss it we will report the bound we got. The baselines are raw Patram, Patram with its own abstentions, a confidence threshold and two-read agreement. All of them use the same stored answers.

## Results so far

**Pilot: 20 development invoices, 160 fields.** An unsafe value is wrong, or belongs to a field that needs a person, such as a total the invoice itself contradicts.

| System | Fields let through | Unsafe | Invoices affected |
|---|---|---|---|
| Raw Patram | 157 | 22 | 11 |
| Patram, respecting its own abstentions | 152 | 18 | 11 |
| Two reads agree | 135 | 8 | 7 |
| Satyapan's checks, before the risk model | 124 | 0 | 0 |

These counts show how the system behaves. They are not an accuracy claim: the sample is small, and we improved two rules after seeing these invoices. Without the invoice checks, 5 unsafe values would have passed.

## Where it fails

- **GSTINs are Patram's weak field.** They account for 21 of the 30 wrong reads in the pilot, usually through a swapped, dropped or added character.
- **Some errors pass every check.** In the Playground sample, which had one read per field, our checks caught 13 of 20 wrong values and flagged none of the 205 correct ones. The other 7 included plausible invented values on a badly blurred page.
- **A check digit can be fooled.** One invoice prints an invalid GSTIN with an I. Patram read it as a 1, which happens to make it valid.
- **Planted instructions can go unnoticed.** Patram reported 2 of the 3 in the pilot. It followed none of them.
- **It is still cautious.** 17 correct pilot fields went to a person.
- **Synthetic invoices are not real ones.** We have not tested on real scans or public benchmarks.

## Next steps

Finish calibration, certify once, then run the held-out and stress sets. After that: public receipt and document benchmarks, invoices shared with permission by an accounting firm, and live upload in the review app, which today shows stored reads.

**Reproduce it.** Every raw Patram answer is stored, so results can be recomputed without a GPU. See the README for commands.
