// Speaker notes. generate_deck.js puts them in the .pptx and writes SPEAKER_NOTES.md from the same text.
// m = metrics.json, n = number formatter.
module.exports = (m, n) => {
  const s = m.systems, st = m.status, k = m.unsafe_kinds_one_read, sp = m.splits;
  return [
    {
      title: "Cover", purpose: "Say what Satyapan is in one breath.", message: "Every extracted field should come with a reason to trust it.",
      say: "This is Satyapan. The word means verification. BharatGen's Patram 1.5 reads a GST invoice, and Satyapan decides which of those values can be trusted, which need a person, and which should be left blank. The invoice on this slide is one of our synthetic ones. Patram read the buyer's GSTIN three times. Two readings turned the letter O into a zero. The GSTIN's own check digit only fits the letter O.",
      next: "Why does a second opinion matter when the model reads so well?",
      detail: ["Invoice dev-0000 from the development set. The readings and the check-digit result are stored in app/static/site/pilot.json.", "Track 3: how to make Patram's answers accurate enough to trust without a person checking each one."],
      qa: [["Is this an official GST tool?", "No. It is not connected to the GST portal or registry. A valid check digit means the number is well formed, not that the business is registered."]],
    },
    {
      title: "The problem", purpose: "Show that good reading and trustworthy data are different things.", message: "A value can be read perfectly and still be unsafe to use.",
      say: `Look at this invoice. The figures say six lakh thirty-nine thousand. The words say six lakh forty-eight thousand. Patram read the figures correctly every time. The page contradicts itself, and an extraction tool would pass the number on without a word. On our 300 calibration invoices, one Patram reading gave ${n(s.one_read.accepted)} values for five key fields. ${s.one_read.unsafe} of them should not have been accepted. About half were misreadings. The rest came from pages that should not be accepted without a person.`,
      next: "So we built the part that notices.",
      detail: [`Invoice calib-0022. Difference between figures and words: ₹9,000.`, `Unsafe kinds for one reading: ${k.misread} misread, ${k.wrong_doc} on documents that are not tax invoices, ${k.words_mismatch} words against figures, ${k.arithmetic_error} printed sums that do not add up, ${k.invalid_gstin_printed} GSTINs printed with a bad check digit, ${k.occlusion} covered value.`, "Unsafe means the value is wrong, or the document needs a person even though the value was read correctly.", "The set is deliberately difficult: half the images are damaged and more than half the invoices carry a planted difficulty. This is not an industry error rate."],
      qa: [["Do real invoices fail this often?", "We do not claim that. The set was built to be hard. It shows which failures exist, not how common they are in the field."], ["Why count a correctly read value as unsafe?", "If the invoice contradicts itself, posting either number without asking is the mistake."]],
    },
    {
      title: "The solution", purpose: "Show the real product and its four steps.", message: "Satyapan sits between extraction and the ledger.",
      say: "This is the running application. The invoice is on the left. On the right is one field, the total, with every reading Patram gave and the checks that failed. A reviewer sees why the field was held, confirms or corrects it, and moves on. The checks are fixed rules, so the same evidence always gives the same decision.",
      next: "Here is what happens between the page and that decision.",
      detail: ["Both pictures are photographs of the app at localhost:8321, invoice calib-0027, taken by presentation/capture.mjs.", "The app shows stored Patram 1.5 answers and has no upload. The same review desk is online at priyansh2308-satyapan.static.hf.space, as static files.", "Until certification passes, the app does not auto-accept anything: fields that pass every check are still shown for confirmation."],
      qa: [["Can I upload my own invoice?", "Not in the app. There is a command and a Kaggle notebook for that, using the same reading steps and rules. They are tested on stored answers and have not yet been run live on a new invoice. Patram needs one GPU with about 22 GB, or two with about 15 GB."]],
    },
    {
      title: "How it works", purpose: "Separate what the model does from what we built.", message: "Patram does all the reading. Satyapan does all the deciding.",
      say: "Green is Patram. It reads the whole page as structured data, then each field alone, and then any field still in doubt again from an enlarged half of the page. White is Satyapan. It lines up the readings, records them as evidence, runs eleven fixed checks and routes every field to one of three outcomes. No language model takes part in the decision.",
      next: "Let us look at exactly what we ask Patram.",
      detail: ["Code: src/satyapan/pipeline.py (reads), decide/evidence.py, decide/checks.py, decide/policy.py.", "Weights pinned to revision 02bef1fe, BF16, greedy decoding, two T4 GPUs on Kaggle.", "The image encoding is reused between questions about the same page. In our test this was 3.8 times faster and gave identical text on all 358 answers."],
      qa: [["Why not ask the model to check itself?", "We tried on the development set. Patram said the sums add up on both invoices where they do not. Arithmetic belongs in code."], ["What about PDFs?", "The command reads one chosen page of a PDF. Invoices that run over several pages are not supported."]],
    },
    {
      title: "Patram integration", purpose: "Show real use of several Patram 1.5 abilities, and be clear about the ones we left out.", message: "We use Patram as a careful reader that can be asked in different ways.",
      say: "All of these answers are for the same blurred invoice. Asked for everything at once, Patram offers a GSTIN with characters missing. Asked for that field alone, it says it does not know, and says why. That honesty is a Patram ability, and we treat it as evidence. Because Patram works from the page image, the layout, the table and the damage are all visible to it.",
      next: "Now the part that is ours.",
      detail: ["Prompts are frozen at version v1 in src/satyapan/patram/prompts.py.", "Three page questions: document type and title, image quality, and any instruction printed for a computer. Text on the page is treated as data, never as an instruction.", "Table reading is used through the line_items list in the JSON answer. The separate table-parsing mode was tried on the development set only."],
      qa: [["Do you fine-tune?", "No. The open weights are used as released."], ["Why not Patram's own confidence?", "We used the token probabilities as a baseline. The results slide shows how that compares."]],
    },
    {
      title: "The innovation", purpose: "Show the core idea on one real case.", message: "Agreement is not enough. The page has to agree with itself.",
      say: "This is the most useful case we found. Patram read the total three times. Two readings agree on 27,544. A voting system would accept it. But the taxable value plus the tax comes to 27,541 after rounding, and the amount in words says 27,541. Both checks fail, so the field goes to a person. The printed total is 27,541. The majority was wrong, and the invoice itself told us.",
      next: "One good case proves nothing, so how do we test it?",
      detail: ["Invoice calib-0027. Taxable 23,538.00 plus tax 4,002.84 is 27,540.84; the invoice rounds to 27,541. The check allows ₹1 for rounding.", "Only the two GSTINs and three amounts can ever be accepted. Invoice number, date and place of supply have no cross-check on the page, so a person always confirms them.", `Outcomes on calibration (${n(m.fields)} fields): ${n(st.ACCEPT)} accept, ${n(st.SEND_FOR_REVIEW)} review, ${n(st.ABSTAIN)} abstain.`],
      qa: [["Does the GSTIN check digit catch everything?", "It catches a single wrong character, which we tested. Two mistakes can cancel out, and it cannot tell whether a business is registered."], ["Where is the evidence located on the page?", "We record the field, the kind of reading and the half of the page used. We do not draw boxes around the source text."]],
    },
    {
      title: "How we test", purpose: "Show that the test was designed before the results.", message: "Data used to build the rules is never used to prove them.",
      say: `We generated ${n(Object.values(sp).reduce((a, x) => a + x.n, 0))} synthetic invoices in five separate sets, because no public GST invoice set has labels for when a system should refuse. The rules were chosen on the calibration set and then frozen. Certification uses 400 different invoices and is scored once. The pass mark was fixed beforehand: no invoice with an unsafe accepted field, out of at least 299. After that come two layouts the system has never seen, a stress set, and 100 real public receipts.`,
      next: "Here is what we can show today.",
      detail: ["Protocol: docs/EVALUATION_PROTOCOL.md, written on 21 December before any Patram output existed. Later changes are dated in docs/EXPERIMENTS.md.", "What changed: the first design used a statistical risk model with a threshold. On calibration it could accept nothing, so fixed rules replaced it and were frozen before Patram read any certification invoice.", "Zero failures in 299 independent invoices gives a one-sided 95% Clopper-Pearson upper bound of 1%.", "Every image has a SHA-256 hash in data/manifests. The five sets use different random seeds.", "Baselines run on the same stored Patram answers, so the comparison is fair."],
      qa: [["Why synthetic data?", "Real invoices carry personal and business data, and we would not know the right answer for each hard case. The public receipts test real photographs."], ["Did you change the rules after seeing results?", "Yes, once, after calibration and before certification. The protocol records it. That is why certification uses 400 other invoices and is scored once."], ["What if certification fails?", "We report the bound we actually get and do not claim 1%."]],
    },
    {
      title: "Results", purpose: "Give the numbers, the cost and the gap.", message: "The checks remove the unsafe values on the calibration set, at the cost of more review.",
      say: `On 300 calibration invoices, one reading let ${s.one_read.unsafe} unsafe values through. Requiring two readings to agree left ${s.two_reads.unsafe}. Satyapan accepted ${n(s.satyapan.accepted)} values and none was unsafe. If we instead take Patram's ${n(s.satyapan.accepted)} most confident answers, about 129 are unsafe. The price is ${m.correct_values_held_for_review} correct values that a person had to look at. And the important caution: we chose the rules on these same invoices. The certification test on 400 others has not been scored.`,
      next: "What can this do today, and what can it not do?",
      detail: [`Denominator: ${n(s.satyapan.of)} values, five fields on 300 invoices. Accepted: one reading ${n(s.one_read.accepted)}, two readings ${n(s.two_reads.accepted)}, Satyapan with invoice checks off ${n(s.no_checks.accepted)}, Satyapan ${n(s.satyapan.accepted)}.`, `Invoices with at least one unsafe accepted value: ${s.one_read.invoices_with_unsafe}, ${s.two_reads.invoices_with_unsafe}, ${s.no_checks.invoices_with_unsafe} and ${s.satyapan.invoices_with_unsafe} of 300.`, "All numbers come from presentation/metrics.json, computed from results/evidence/calib.jsonl by presentation/metrics.py.", "The confidence curve ranks single readings by mean token log-probability. Tied scores make the count at 1,005 either 129 or 130."],
      qa: [["So is it 100% accurate?", "No. Zero unsafe values on data used to choose the rules is what you would hope to see, not proof. The certification result will be the first fair number."], ["Is one third of values going to review too many?", `Of the ${n(s.satyapan.of - s.satyapan.accepted)} held, ${m.correct_values_held_for_review} were correct. The others were wrong, missing or on pages that need a person.`]],
    },
    {
      title: "Use and limits", purpose: "Be useful and honest about scope.", message: "A working prototype for one document type, with clear gaps.",
      say: "This is for anyone who types purchase invoices into accounting software: small businesses, their accountants and accounts-payable teams. The value is in where people spend attention. In this picture the place of supply is not on the invoice. The system leaves it empty and says why, instead of guessing. The right-hand column is what we have not done.",
      next: "To close.",
      detail: ["The review screen, evidence view, corrections and JSON export work today on stored reads, on a computer and online.", "Tests: 275 automated tests pass.", "Production would need a hosted GPU, access control, an audit log, tests on real invoices with permission, and links to accounting software."],
      qa: [["Who are your users?", "We have no customers and claim none. The need is our reasoning from the workflow, not a field study."], ["Does it work for other documents?", "The approach needs a document that repeats its facts. Receipts are next; code for them exists but has not been run."]],
    },
    {
      title: "Close", purpose: "Leave one sentence behind.", message: "Patram reads the page. Satyapan verifies the evidence.",
      say: "Patram reads the page. Satyapan verifies the evidence. The code, the data, the prompts and the evaluation are in the repository. The review desk is online, and there is a film of the application running. Thank you.",
      next: "Questions.",
      detail: ["Repository: github.com/priyansh-narang2308/satyapan", "Film: youtu.be/c8v992e_H70", "Review desk: priyansh2308-satyapan.static.hf.space. It shows stored answers for 320 synthetic invoices and does not run the model."],
      qa: [["What would you do with another month?", "Host the model, test on real invoices with permission, and extend the checks to purchase orders and delivery notes."]],
    },
  ];
};
