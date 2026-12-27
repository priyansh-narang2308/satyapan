# Speaker notes

Written by `generate_deck.js` from `notes.js`; the same text is in the notes pane of the PowerPoint file. About five minutes in all.

## 1. Cover

**Purpose.** Say what Satyapan is in one breath.

**The one message.** Every extracted field should come with a reason to trust it.

**Say.** This is Satyapan. The word means verification. BharatGen's Patram 1.5 reads a GST invoice, and Satyapan decides which of those values can be trusted, which need a person, and which should be left blank. The invoice on this slide is one of our synthetic ones. Patram read the buyer's GSTIN three times. Two readings turned the letter O into a zero. The GSTIN's own check digit only fits the letter O.

**Transition.** Why does a second opinion matter when the model reads so well?

**Technical detail**

- Invoice dev-0000 from the development set. The readings and the check-digit result are stored in app/static/site/landing.json.
- Track 3: how to make Patram's answers accurate enough to trust without a person checking each one.

**Likely questions**

- *Is this an official GST tool?* No. It is not connected to the GST portal or registry. A valid check digit means the number is well formed, not that the business is registered.

## 2. The problem

**Purpose.** Show that good reading and trustworthy data are different things.

**The one message.** A value can be read perfectly and still be unsafe to use.

**Say.** Look at this invoice. The figures say six lakh thirty-nine thousand. The words say six lakh forty-eight thousand. Patram read the figures correctly every time. The page contradicts itself, and an extraction tool would pass the number on without a word. On our 300 calibration invoices, one Patram reading gave 1,422 values for five key fields. 241 of them should not have been accepted. About half were misreadings. The rest came from pages that should not be accepted without a person.

**Transition.** So we built the part that notices.

**Technical detail**

- Invoice calib-0022. Difference between figures and words: ₹9,000.
- Unsafe kinds for one reading: 123 misread, 60 on documents that are not tax invoices, 19 words against figures, 19 printed sums that do not add up, 19 GSTINs printed with a bad check digit, 1 covered value.
- Unsafe means the value is wrong, or the document needs a person even though the value was read correctly.
- The set is deliberately difficult: half the images are damaged and more than half the invoices carry a planted difficulty. This is not an industry error rate.

**Likely questions**

- *Do real invoices fail this often?* We do not claim that. The set was built to be hard. It shows which failures exist, not how common they are in the field.
- *Why count a correctly read value as unsafe?* If the invoice contradicts itself, posting either number without asking is the mistake.

## 3. The solution

**Purpose.** Show the real product and its four steps.

**The one message.** Satyapan sits between extraction and the ledger.

**Say.** This is the running application. The invoice is on the left. On the right is one field, the total, with every reading Patram gave and the checks that failed. A reviewer sees why the field was held, confirms or corrects it, and moves on. The checks are fixed rules, so the same evidence always gives the same decision.

**Transition.** Here is what happens between the page and that decision.

**Technical detail**

- Both pictures are photographs of the app at localhost:8321, invoice calib-0027, taken by presentation/capture.mjs.
- The app shows stored Patram 1.5 answers and has no upload. The same review desk is online at priyansh2308-satyapan.static.hf.space, as static files.
- The app accepts a value by itself only if the rules it runs have passed certification. The first attempt did not pass. The second did, on 27 December.

**Likely questions**

- *Can I upload my own invoice?* Not in the app. There is a command and a Kaggle notebook for that, using the same reading steps and rules. They are tested on stored answers and have not yet been run live on a new invoice. Patram needs one GPU with about 22 GB, or two with about 15 GB.

## 4. How it works

**Purpose.** Separate what the model does from what we built.

**The one message.** Patram does all the reading. Satyapan does all the deciding.

**Say.** Green is Patram. It reads the whole page as structured data, then each field alone, and then any field still in doubt again from an enlarged half of the page. White is Satyapan. It lines up the readings, records them as evidence, runs eleven fixed checks and routes every field to one of three outcomes. No language model takes part in the decision.

**Transition.** Let us look at exactly what we ask Patram.

**Technical detail**

- Code: src/satyapan/pipeline.py (reads), decide/evidence.py, decide/checks.py, decide/policy.py.
- Weights pinned to revision 02bef1fe, BF16, greedy decoding, two T4 GPUs on Kaggle.
- The image encoding is reused between questions about the same page. In our test this was 3.8 times faster and gave identical text on all 358 answers.

**Likely questions**

- *Why not ask the model to check itself?* We tried on the development set. Patram said the sums add up on both invoices where they do not. Arithmetic belongs in code.
- *What about PDFs?* The command reads one chosen page of a PDF. Invoices that run over several pages are not supported.

## 5. Patram integration

**Purpose.** Show real use of several Patram 1.5 abilities, and be clear about the ones we left out.

**The one message.** We use Patram as a careful reader that can be asked in different ways.

**Say.** All of these answers are for the same blurred invoice. Asked for everything at once, Patram offers a GSTIN with characters missing. Asked for that field alone, it says it does not know, and says why. That honesty is a Patram ability, and we treat it as evidence. Because Patram works from the page image, the layout, the table and the damage are all visible to it.

**Transition.** Now the part that is ours.

**Technical detail**

- Prompts are frozen at version v1 in src/satyapan/patram/prompts.py.
- Three page questions: document type and title, image quality, and any instruction printed for a computer. Text on the page is treated as data, never as an instruction.
- Table reading is used through the line_items list in the JSON answer. The abilities on the bottom row were tried on 8 development invoices only, 7 questions each: results/deep. That is too few for rates.
- In that study Patram copied the total and the amount in words exactly on all 8 invoices, and still said they matched on the 4 where they do not. This is why the comparison is done in code.
- Patram's token probabilities serve only as a baseline to compare against.

**Likely questions**

- *Do you fine-tune?* No. The open weights are used as released.
- *Why not Patram's own confidence?* We used the token probabilities as a baseline. The results slide shows how that compares.

## 6. The innovation

**Purpose.** Show the core idea on one real case.

**The one message.** Agreement is not enough. The page has to agree with itself.

**Say.** This is the most useful case we found. Patram read the total three times. Two readings agree on 27,544. A voting system would accept it. But the taxable value plus the tax comes to 27,541 after rounding, and the amount in words says 27,541. Both checks fail, so the field goes to a person. The printed total is 27,541. The majority was wrong, and the invoice itself told us.

**Transition.** One good case proves nothing, so how do we test it?

**Technical detail**

- Invoice calib-0027. Taxable 23,538.00 plus tax 4,002.84 is 27,540.84; the invoice rounds to 27,541. The check allows ₹1 for rounding.
- Only the two GSTINs and three amounts can ever be accepted. Invoice number, date and place of supply have no cross-check on the page, so a person always confirms them.
- Outcomes on calibration with the current rules (2,400 fields): 910 accept, 1,396 review, 94 abstain.

**Likely questions**

- *Does the GSTIN check digit catch everything?* It catches a single wrong character, which we tested. Two mistakes can cancel out, and it cannot tell whether a business is registered.
- *Where is the evidence located on the page?* We record the field, the kind of reading and the half of the page used. We do not draw boxes around the source text.

## 7. How we test

**Purpose.** Show that the test was designed before the results.

**The one message.** Data used to build the rules is never used to prove them.

**Say.** We generated 1,640 synthetic invoices in six separate sets, because no public GST invoice set has labels for when a system should refuse. The rules were chosen on the calibration set and then frozen. Certification uses 400 different invoices and is scored once. The pass mark was fixed beforehand: no invoice with an unsafe accepted field, out of at least 299. Our first attempt had two, so it failed, and we say so. We made the rules stricter, froze them again and built 400 more invoices. The second attempt had none, so it passed. A stress set of difficult documents has been scored too. So have 100 real public receipts, and there it was not safe: 9 of 163 accepted values were unsafe. On 250 invoices in two layouts it had never seen, 1 of 259 accepted values was unsafe, and most values went to a person.

**Transition.** Here are the numbers.

**Technical detail**

- Protocol: docs/EVALUATION_PROTOCOL.md, written on 21 December before any Patram output existed. Later changes are dated in docs/EXPERIMENTS.md.
- What changed: the first design used a statistical risk model with a threshold. On calibration it could accept nothing, so fixed rules replaced it and were frozen before Patram read any certification invoice. After the first certification failed, the amount rules were made stricter and frozen again.
- The runner refuses to score a used set with new rules. The second attempt is also reported at 97.5% confidence, because it is a second try.
- Zero failures in 299 independent invoices gives a one-sided 95% Clopper-Pearson upper bound of 1%.
- The unseen layouts: one invoice in 250 is 0.4%, within the 1% fixed beforehand, with a 95% bound of 1.9%. The mistake was an invalid GSTIN with a letter O that Patram read as a zero. Few values were accepted mainly because Patram often gave the seller's name as the page title.
- Every image has a SHA-256 hash in data/manifests. The six sets use different random seeds.
- Baselines run on the same stored Patram answers, so the comparison is fair.

**Likely questions**

- *Why synthetic data?* Real invoices carry personal and business data, and we would not know the right answer for each hard case. The public receipts are real photographs, and they show the limit: the rules made for GST invoices are not safe there.
- *Did you change the rules after seeing results?* Yes, twice: after calibration, and after the first certification failed. The protocol dates both. Each time, the new rules are tested on invoices nobody has used.
- *Isn't a second attempt just trying until it works?* It would be on the same invoices. These were 400 new ones, scored once, and we report both attempts. We also give the stricter 97.5% bound, and it still passes: 0.92%.

## 8. Results

**Purpose.** Give the numbers, the cost and the gap.

**The one message.** On 400 unseen invoices, unsafe values fall from 300 to 0, and our 1% target is met.

**Say.** These are 400 invoices the rules had never seen. One Patram reading let 300 unsafe values through. Requiring two readings to agree left 207. Satyapan accepted 1,250 values, and none was unsafe. If we instead take Patram's 1,250 most confident answers, 142 are unsafe. The price is 401 correct values that a person had to look at. Our limit was zero, so this passed. With 95% confidence, fewer than 1% of invoices like these contain a wrong accepted value. Now the honest part. This was our second try. The first let 2 wrong amounts through, each hidden by another figure on the page, so we made the rules for amounts stricter. On 140 deliberately difficult documents, one reading let 166 unsafe values through and Satyapan none, but it accepted only 265 of 700. When pages get bad, it asks for help.

**Transition.** What can this do today, and what can it not do?

**Technical detail**

- Denominator: 2,000 values, five fields on 400 invoices. Accepted: one reading 1,905, two readings 1,695, Satyapan with invoice checks off 1,354, Satyapan 1,250.
- Invoices with at least one unsafe accepted value: 177, 135, 54 and 0 of 400. The upper bound for Satyapan is 0.75% at 95% confidence and 0.92% at 97.5%.
- First attempt, rules version 2: 1,347 accepted, 2 unsafe, a bound of 1.57%. Its two mistakes follow.
- certify-0158, tilted: all three readings gave the grand total as the taxable value, and the tax was read as 0, so the sum still added up.
- certify-0272, blurred: the tax was read as 11.25 instead of 11.26. The check allowed 2 paise.
- Stress test, accepted and unsafe, of 700: one reading 637 and 166, two readings 500 and 89, no checks 319 and 17, Satyapan 265 and 0. Under motion blur it accepted 3 of 85.
- Numbers come from presentation/metrics.json, computed from results/certify2 and results/stress by presentation/metrics.py. The confidence curve ranks single readings by mean token log-probability.

**Likely questions**

- *So is it safe enough?* By our own standard, for invoices like these: synthetic, in four layouts. Real scanned invoices need their own test before anyone relies on it.
- *Did you just tune until it passes?* No. The used invoices can't be scored again. The stricter rules faced 400 new ones, once, and we report both attempts.
- *Is more than a third of values going to review too many?* Of the 750 held, 401 were correct. The others were wrong, missing or on pages that need a person. That is the price of no unsafe value.

## 9. Use and limits

**Purpose.** Be useful and honest about scope.

**The one message.** A working prototype for one document type, with clear gaps.

**Say.** This is for anyone who types purchase invoices into accounting software: small businesses, their accountants and accounts-payable teams. The value is in where people spend attention. In this picture the place of supply is not on the invoice. The system leaves it empty and says why, instead of guessing. The right-hand column is what we have not done. The first real documents we tried, public receipts, showed that the rules do not carry over: a receipt repeats too little to check.

**Transition.** To close.

**Technical detail**

- The review screen, evidence view, corrections and JSON export work today on stored reads, on a computer and online.
- Tests: 304 automated tests pass.
- Production would need a hosted GPU, access control, an audit log, tests on real invoices with permission, and links to accounting software.

**Likely questions**

- *Who are your users?* We have no customers and claim none. The need is our reasoning from the workflow, not a field study.
- *Does it work for other documents?* The approach needs a document that repeats its facts. On 100 real receipts it was safer than Patram alone, but not safe: 9 of 163 accepted values were unsafe, against 54 of 241. On one, the cash paid was read as the total and the change as a service charge, so the sum still balanced.

## 10. Close

**Purpose.** Leave one sentence behind.

**The one message.** Patram reads the page. Satyapan verifies the evidence.

**Say.** Patram reads the page. Satyapan verifies the evidence. The code, the data, the prompts and the evaluation are in the repository. The review desk is online, and there is a film of the application running. Thank you.

**Transition.** Questions.

**Technical detail**

- Repository: github.com/priyansh-narang2308/satyapan
- Film: youtu.be/Z4pcFGWHEAY
- Review desk: priyansh2308-satyapan.static.hf.space. It shows stored answers for 1,110 synthetic invoices and does not run the model.

**Likely questions**

- *What would you do with another month?* Host the model, test on real invoices with permission, and extend the checks to purchase orders and delivery notes.
