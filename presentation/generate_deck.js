// Builds SATYAPAN_PITCH_DECK.pptx and SPEAKER_NOTES.md. All text, shapes, tables and charts are native PowerPoint objects.
// Results are read from metrics.json (written by metrics.py from the stored evidence).
// usage: NODE_PATH=<folder with pptxgenjs>/node_modules node presentation/generate_deck.js
const fs = require("fs"), path = require("path"), pptxgen = require("pptxgenjs"), JSZip = require("jszip");
const A = (p) => path.join(__dirname, "assets", p), OUT = path.join(__dirname, "SATYAPAN_PITCH_DECK.pptx");
const M = JSON.parse(fs.readFileSync(path.join(__dirname, "metrics.json"))), n = (x) => x.toLocaleString("en-IN");
const NOTES = require("./notes.js")(M, n);

// ---- theme: graphite, warm ivory, emerald, amber, coral; two greys ----
const COLORS = { dk1: "101815", lt1: "F6F2E7", dk2: "1C2823", lt2: "FFFFFF", accent1: "57CB8F", accent2: "F0B95B", accent3: "FF9D90", accent4: "0F5A3C", accent5: "9BA8A1", accent6: "55625C", hlink: "57CB8F", folHlink: "9BA8A1" };
const pres = new pptxgen(); pres.layout = "LAYOUT_WIDE"; pres.title = "Satyapan: trust every extracted field"; pres.author = "Satyapan"; pres.theme = { headFontFace: "Inter", bodyFontFace: "Inter" };
const C = pres.SchemeColor, INK = C.text1, IVORY = C.background1, PANEL = C.text2, WHITE = C.background2, GREEN = C.accent1, AMBER = C.accent2, CORAL = C.accent3, DEEP = C.accent4, MIST = C.accent5, SLATE = C.accent6;
const COPY = ["F9C3CF", "FAE08A", "B9D8F5"], PAPER = "FBF8F0", RULE = "D9D3C3"; // the app's three carbon-copy tints; card and rule on ivory
const MONO = "Courier New", X = 0.6, W = 12.13;

// ---- layouts ----
const ph = (name, type, x, y, w, h, o) => ({ placeholder: { options: { name, type, x, y, w, h, margin: 0, ...o }, text: "" } });
const content = (title, bg, fg, muted) => pres.defineSlideMaster({
  title, background: { color: bg }, slideNumber: { x: 12.23, y: 7.02, w: 0.5, h: 0.22, margin: 0, valign: "top", fontSize: 10, color: muted, align: "right", fontFace: "Inter" },
  objects: [ph("section", "body", X, 0.42, 8, 0.24, { fontSize: 12, color: muted, valign: "top" }), ph("title", "title", X, 0.72, W, 0.62, { fontSize: 32, bold: true, color: fg, valign: "top", align: "left" }),
    ph("source", "body", X, 7.02, 11.3, 0.22, { fontSize: 10, color: muted, valign: "top" })],
});
content("Content dark", INK, IVORY, MIST); content("Content light", IVORY, INK, SLATE);
pres.defineSlideMaster({ title: "Statement", background: { color: INK }, objects: [ph("title", "title", X, 1.5, 11.6, 2.0, { fontSize: 48, bold: true, color: IVORY, valign: "top", align: "left" })] });

// ---- helpers ----
const T = (s, text, x, y, w, h, o = {}) => s.addText(text, { x, y, w, h, isTextBox: true, margin: 0, fontSize: 14, valign: "top", align: "left", ...o });
const box = (s, x, y, w, h, fill, o = {}) => s.addShape(pres.ShapeType.roundRect, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: o.line || fill, width: o.line ? 1 : 0 }, objectName: o.name });
const line = (s, x1, y1, x2, y2, color, arrow, width = 1.5) => s.addShape(pres.ShapeType.line, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), flipH: x2 < x1, flipV: y2 < y1, line: { color, width, ...(arrow ? { endArrowType: "triangle" } : {}) } });
const icon = (s, name, x, y, z, alt = "") => s.addImage({ path: A(`diagrams/${name}.png`), x, y, w: z, h: z, altText: alt });
const runs = (...r) => r.map(([text, options]) => ({ text, options: { ...options } }));
const list = (items, o = {}) => items.map((text, i) => ({ text, options: { bullet: { indent: 14 }, breakLine: i < items.length - 1, paraSpaceAfter: 7, ...o } }));
let no = 0;
function slide(layout, section, title, source) {
  const s = pres.addSlide({ masterName: layout, sectionTitle: section }); no++;
  s.addText(title, { placeholder: "title" });
  if (layout !== "Statement") { s.addText(`${String(no).padStart(2, "0")}   ${NOTES[no - 1].title}`, { placeholder: "section" }); s.addText(source, { placeholder: "source" }); }
  const N = NOTES[no - 1]; s.addNotes(`${N.say}\n\nNext: ${N.next}\n\nDetail:\n${N.detail.map((d) => "- " + d).join("\n")}`);
  return s;
}
const F = M.second_certification, S = M.systems, five = n(S.satyapan.of);
["The problem", "The product", "The evidence", "Where it stands"].forEach((title) => pres.addSection({ title }));

// ---- 1 cover ----
{
  const s = slide("Statement", "The problem", [{ text: "SATYAPAN" }]);
  s.addImage({ path: A("graphics/logo.png"), x: X, y: 0.72, w: 0.52, h: 0.52, altText: "Satyapan logo" });
  s.addImage({ path: A("graphics/wordmark_hindi.png"), x: X, y: 2.28, w: 1.24, h: 0.68, altText: "Satyapan written in Devanagari" });
  T(s, "Trust every extracted field.", X, 3.3, 5.7, 0.55, { fontSize: 26, color: GREEN, bold: true });
  T(s, "Evidence-backed document intelligence powered by BharatGen Patram 1.5.", X, 3.98, 5.0, 0.8, { fontSize: 17, color: IVORY });
  T(s, runs(["Track 3: Zero Silent Errors", { bold: true, color: IVORY, breakLine: true }], ["Patram Innovision Hackathon 2026", { color: MIST }]), X, 6.3, 5.4, 0.6, { fontSize: 14 });
  s.addImage({ path: A("graphics/cover_invoice.png"), x: 6.75, y: 0.72, w: 5.98, h: 3.3, altText: "A synthetic tax invoice from the project's development set" });
  T(s, "Patram read the buyer's GSTIN three times", 6.75, 4.3, 5.98, 0.28, { fontSize: 14, color: MIST });
  [["Whole invoice", "O"], ["Field alone", "0"], ["Enlarged page half", "0"]].forEach(([who, ch], i) => {
    const y = 4.68 + i * 0.5; s.addShape(pres.ShapeType.rect, { x: 6.75, y, w: 5.98, h: 0.5, fill: { color: COPY[i] }, line: { color: COPY[i], width: 0 } });
    T(s, who, 6.95, y, 2.3, 0.5, { valign: "middle", color: INK });
    T(s, runs(["07BV", {}], [ch, { color: ch === "0" ? "B3261A" : DEEP, underline: { style: "sng" } }], ["PI5665M1ZT", {}]), 9.3, y, 3.3, 0.5, { fontFace: MONO, bold: true, fontSize: 18, valign: "middle", color: INK });
  });
  icon(s, "pass_green", 6.75, 6.4, 0.26); T(s, "The GSTIN's own check digit fits only the letter O.", 7.12, 6.38, 5.6, 0.3, { fontSize: 15, bold: true, color: IVORY, valign: "middle" });
}

// ---- 2 problem ----
{
  const s = slide("Content dark", "The problem", "Document extraction is not the same as document trust.", "Left: synthetic invoice calib-0022, as given to Patram. Right: one Patram reading of 300 synthetic calibration invoices, five fields each. The set is deliberately difficult.");
  T(s, "Patram read these figures correctly, three times out of three. The page still cannot be trusted.", X, 1.95, 6.9, 0.55, { fontSize: 16, color: IVORY });
  s.addImage({ path: A("graphics/contradiction.png"), x: X, y: 2.72, w: 6.9, h: 1.923, altText: "Bottom of a synthetic invoice: total 6,39,712.00 in figures, six lakh forty eight thousand seven hundred twelve in words" });
  s.addShape(pres.ShapeType.roundRect, { x: 6.02, y: 4.02, w: 1.47, h: 0.27, rectRadius: 0.04, fill: { type: "none" }, line: { color: "B3261A", width: 2.25 } });
  s.addShape(pres.ShapeType.roundRect, { x: X + 0.03, y: 4.425, w: 4.15, h: 0.2, rectRadius: 0.04, fill: { type: "none" }, line: { color: "B3261A", width: 2.25 } });
  [["Figures say", "₹6,39,712", IVORY], ["Words say", "₹6,48,712", IVORY], ["They differ by", "₹9,000", CORAL]].forEach(([a, b, c], i) => { T(s, a, X + i * 2.35, 4.95, 2.2, 0.28, { color: MIST }); T(s, b, X + i * 2.35, 5.22, 2.25, 0.45, { fontSize: 24, bold: true, color: c }); });
  T(s, "A wrong value that has been accepted looks just like a right one. It moves on into the books, the tax return and the payment.", X, 6.02, 6.9, 0.6, { fontSize: 15, color: IVORY });
  T(s, runs([`${S.one_read.unsafe}`, { fontSize: 44, bold: true, color: CORAL }], [` of ${n(S.one_read.accepted)} values`, { fontSize: 18, bold: true, color: IVORY }]), 8.15, 1.85, 4.58, 0.7, { valign: "bottom" });
  T(s, "from one Patram reading should not have been accepted without a person.", 8.15, 2.62, 4.58, 0.5, { color: MIST });
  const k = M.unsafe_kinds_one_read, rows = [["Misread or incomplete", k.misread], ["Not a tax invoice", k.wrong_doc], ["Words against figures", k.words_mismatch], ["Sums that do not add up", k.arithmetic_error], ["Invalid GSTIN printed", k.invalid_gstin_printed], ["Value covered", k.occlusion]];
  s.addChart(pres.charts.BAR, [{ name: "Unsafe values", labels: rows.map((r) => r[0]), values: rows.map((r) => r[1]) }], { x: 8.0, y: 3.25, w: 4.8, h: 3.5, layout: { x: 0.43, y: 0.0, w: 0.53, h: 0.98 }, barDir: "bar", catAxisOrientation: "maxMin", chartColors: [CORAL], barGapWidthPct: 55, showValue: true, dataLabelPosition: "outEnd", dataLabelColor: IVORY, dataLabelFontSize: 14, dataLabelFontBold: true, dataLabelFontFace: "+mn-lt", dataLabelFormatCode: "0", catAxisLabelColor: IVORY, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", catAxisLineShow: false, valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 140, valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, altText: "Bar chart: why 241 values from one reading were unsafe" });
}

// ---- 3 solution ----
{
  const s = slide("Content dark", "The product", "Introducing Satyapan.", "Photographs of the running application, synthetic invoice calib-0027. It shows stored Patram 1.5 answers and has no upload.");
  T(s, "A review desk that shows what Patram read, what the invoice itself says, and why a field needs a person.", X, 1.42, 11.8, 0.35, { fontSize: 16, color: MIST });
  s.addImage({ path: A("screenshots/review_desk_blurred_invoice.png"), x: X, y: 2.0, w: 6.75, h: 3.797, altText: "Satyapan review desk with a blurred invoice and its extracted fields" });
  s.addImage({ path: A("screenshots/evidence_total_amount.png"), x: 7.55, y: 2.0, w: 5.18, h: 3.604, altText: "Close-up: three readings of the total and two failed checks" });
  line(s, 7.35, 2.0, 7.35, 5.8, SLATE, false, 1);
  T(s, "The same field, enlarged", 7.55, 5.64, 5.1, 0.22, { fontSize: 11, color: MIST });
  [["scan", "Document", "One page image of an invoice"], ["read", "Patram extraction", "Eight fields, each read at least twice"], ["check", "Verification", "Eleven fixed checks"], ["decide", "Decision", "Accept, review or abstain"]].forEach(([i, h, d], c) => {
    const x = X + c * 3.1; icon(s, `${i}_green`, x, 6.14, 0.42); T(s, h, x + 0.57, 6.1, 2.2, 0.26, { bold: true, color: IVORY }); T(s, d, x + 0.57, 6.36, 2.25, 0.46, { fontSize: 12, color: MIST });
    if (c) line(s, x - 0.42, 6.35, x - 0.12, 6.35, MIST, true);
  });
}

// ---- 4 how it works ----
{
  const s = slide("Content light", "The product", "From document perception to verified decisions.", "Implemented in src/satyapan/pipeline.py and src/satyapan/decide. Weights: bharatgenai/Patram1.5-7B, revision 02bef1fe, unchanged.");
  s.addShape(pres.ShapeType.ellipse, { x: X, y: 1.53, w: 0.17, h: 0.17, fill: { color: DEEP }, line: { color: DEEP, width: 0 } }); T(s, "Patram 1.5 reads", X + 0.27, 1.48, 2.0, 0.28, { bold: true, color: DEEP, valign: "middle" });
  s.addShape(pres.ShapeType.ellipse, { x: 3.0, y: 1.53, w: 0.17, h: 0.17, fill: { color: PAPER }, line: { color: SLATE, width: 1 } }); T(s, "Satyapan prepares, checks and decides. No language model takes part in the decision.", 3.27, 1.48, 9.4, 0.28, { color: SLATE, valign: "middle" });
  const card = (x, y, w, h, num, head, body) => { box(s, x, y, w, h, PAPER, { line: RULE }); T(s, num, x + 0.2, y + 0.17, 0.4, 0.24, { fontSize: 12, color: SLATE }); T(s, head, x + 0.2, y + 0.43, w - 0.35, 0.3, { fontSize: 16, bold: true, color: INK }); T(s, body, x + 0.2, y + 0.8, w - 0.35, h - 0.9, { color: SLATE }); };
  const y1 = 2.05, h1 = 2.0, y2 = 4.75, h2 = 2.0;
  card(X, y1, 2.45, h1, "1", "Ingestion", "One invoice image, identified by its hash");
  card(3.45, y1, 2.75, h1, "2", "Page preparation", "Blur and tilt measured; top and bottom halves enlarged twice");
  box(s, 6.6, y1, 6.13, h1, DEEP); T(s, "3", 6.8, y1 + 0.17, 0.4, 0.24, { fontSize: 12, color: IVORY }); T(s, "Patram 1.5 document understanding", 6.8, y1 + 0.43, 5.7, 0.3, { fontSize: 16, bold: true, color: IVORY });
  [["Whole page", "as structured JSON"], ["Each field alone", "OCR 3.0"], ["Enlarged half", "only if in doubt"]].forEach(([a, b], i) => { const x = 6.8 + i * 1.95; s.addShape(pres.ShapeType.roundRect, { x, y: y1 + 0.92, w: 1.83, h: 0.84, rectRadius: 0.06, fill: { color: COPY[i] }, line: { color: COPY[i], width: 0 } }); T(s, runs([a, { bold: true, fontSize: 13, breakLine: true }], [b, { fontSize: 12 }]), x + 0.1, y1 + 0.92, 1.68, 0.84, { color: INK, valign: "middle" }); });
  card(X, y2, 2.45, h2, "4", "Structured fields", "Amounts, dates and GSTINs put in one form");
  card(3.45, y2, 2.75, h2, "5", "Evidence record", "Every reading kept with its source, including \u201cI don\u2019t know\u201d");
  card(6.6, y2, 2.75, h2, "6", "Fixed checks", "Eleven rules on GSTINs, sums, tax split, words and dates");
  box(s, 9.75, y2, 2.98, h2, PAPER, { line: RULE }); T(s, "7", 9.95, y2 + 0.17, 0.4, 0.24, { fontSize: 12, color: SLATE }); T(s, "Decision and routing", 9.95, y2 + 0.43, 2.7, 0.3, { fontSize: 16, bold: true, color: INK });
  [["accept_deep", "Accept"], ["review_dark", "Send for review"], ["abstain_red", "Abstain"]].forEach(([i, l], j) => { icon(s, i, 9.95, y2 + 0.86 + j * 0.35, 0.24); T(s, l, 10.3, y2 + 0.83 + j * 0.35, 2.3, 0.3, { bold: true, color: INK, valign: "middle" }); });
  line(s, 3.1, y1 + 1, 3.4, y1 + 1, INK, true); line(s, 6.25, y1 + 1, 6.55, y1 + 1, INK, true);
  line(s, 9.66, y1 + h1, 9.66, 4.4, INK); line(s, 9.66, 4.4, 1.82, 4.4, INK); line(s, 1.82, 4.4, 1.82, y2 - 0.04, INK, true);
  line(s, 3.1, y2 + 1, 3.4, y2 + 1, INK, true); line(s, 6.25, y2 + 1, 6.55, y2 + 1, INK, true); line(s, 9.4, y2 + 1, 9.7, y2 + 1, INK, true);
}

// ---- 5 Patram ----
{
  const s = slide("Content light", "The product", "Built around document-native intelligence.", "Answers are Patram's own words for synthetic invoice calib-0027, the blurred page on slide 3; the last two are shortened where marked. Prompts: src/satyapan/patram/prompts.py.");
  T(s, "Patram works from the page image, so layout, tables and damage are all visible to it. We ask the same page in five ways.", X, 1.42, 12.1, 0.35, { fontSize: 15, color: SLATE });
  const H = (t) => ({ text: t, options: { bold: true, fontSize: 12, color: SLATE, border: [{ type: "none" }, { type: "none" }, { pt: 1.5, color: "101815" }, { type: "none" }] } });
  const cell = (t, o = {}) => ({ text: t, options: { fontSize: 13, color: INK, border: [{ type: "none" }, { type: "none" }, { pt: 0.75, color: RULE }, { type: "none" }], ...o } });
  const row = (a, b, c) => [cell(a, { bold: true, fontSize: 14, color: DEEP }), cell(b), cell(c, { fontFace: "Courier New", fontSize: 12 })];
  s.addTable([[H("Patram 1.5 ability"), H("What Satyapan asks"), H("What Patram answered")],
    row("Key-value extraction", "Thirteen fields and the line-item table, as one JSON object", "\"supplier_gstin\": \"07AEPW4000L2A\""),
    row("OCR 3.0, one fact", "\u201cOnly the grand total or net amount payable in figures, exactly as printed. Nothing else.\u201d", "₹ 27,544.00"),
    row("OCR 3.0, enlarged half", "The same question on a page half at twice the size, for fields still in doubt", "₹ 27,544.00"),
    row("Ask anything", "Is this a tax invoice? What is blurred? Does the page give instructions to a computer?", "\"is_tax_invoice\": true\n\"The entire document is heavily blurred and smudged \u2026\""),
    row("Abstention", "\u201cIf it is not on the page or cannot be read, say I don\u2019t know and why.\u201d", "I don't know. The supplier's GSTIN is printed in the \"Supplier\" box, but the characters are too blurred to read reliably \u2026")],
  { x: X, y: 1.95, w: W, colW: [2.6, 4.9, 4.63], rowH: [0.34, 0.56, 0.6, 0.6, 0.66, 0.8], margin: [0.05, 0.3, 0.05, 0.02], valign: "middle", objectName: "Patram abilities used" });
  box(s, X, 5.85, W, 0.95, PAPER, { line: RULE });
  T(s, "Studied, not used in the pipeline", 0.85, 5.85, 3.1, 0.95, { bold: true, color: INK, valign: "middle" });
  T(s, "On 8 development invoices, Patram copied all 27 table rows\u2019 amounts correctly and matched 8 of 8 image pairs. Asked if words and figures agree, it said yes 8 times; 4 did not. So code does that check.", 4.05, 5.85, 8.45, 0.95, { color: SLATE, valign: "middle" });
}

// ---- 6 innovation ----
{
  const s = slide("Content dark", "The evidence", "Every decision needs evidence.", `A real case: synthetic invoice calib-0027, printed total ₹27,541.00. Counts below: ${n(M.fields)} fields on 300 calibration invoices. The app may accept values because these rules passed certification.`);
  T(s, "Two of three readings agreed on this total. All three were wrong, and the invoice itself shows it.", X, 1.42, 12, 0.35, { fontSize: 16, color: MIST });
  T(s, "Three readings of the total", X, 2.0, 3.6, 0.28, { bold: true, color: IVORY });
  [["Whole page", "27,540.00"], ["Field alone", "27,544.00"], ["Enlarged half", "27,544.00"]].forEach(([a, b], i) => { const y = 2.38 + i * 0.62; s.addShape(pres.ShapeType.roundRect, { x: X, y, w: 3.55, h: 0.5, rectRadius: 0.06, fill: { color: COPY[i] }, line: { color: COPY[i], width: 0 } }); T(s, a, X + 0.15, y, 1.5, 0.5, { color: INK, valign: "middle" }); T(s, b, X + 1.6, y, 1.8, 0.5, { color: INK, bold: true, fontSize: 16, align: "right", valign: "middle" }); line(s, 4.15, y + 0.25, 4.95, 3.25, MIST, i === 1); });
  box(s, 5.0, 2.45, 3.05, 1.6, PANEL, { line: MIST }); T(s, "Candidate total", 5.0, 2.62, 3.05, 0.28, { align: "center", color: MIST }); T(s, "₹27,544.00", 5.0, 2.95, 3.05, 0.5, { align: "center", fontSize: 26, bold: true, color: IVORY }); T(s, "2 of 3 readings agree", 5.0, 3.55, 3.05, 0.28, { align: "center", color: MIST });
  T(s, "What the invoice says", 8.95, 2.0, 3.7, 0.28, { bold: true, color: IVORY });
  [["Taxable value plus tax", "23,538.00 + 4,002.84 = 27,540.84"], ["Amount in words", "The words say 27,541.00"]].forEach(([a, b], i) => { const y = 2.38 + i * 0.95; box(s, 8.9, y, 3.83, 0.8, PANEL, { line: CORAL }); icon(s, "fail_coral", 9.02, y + 0.13, 0.22); T(s, a, 9.32, y + 0.1, 3.3, 0.26, { bold: true, color: CORAL }); T(s, b, 9.32, y + 0.4, 3.38, 0.3, { fontSize: 14, color: IVORY }); line(s, 8.9, y + 0.4, 8.1, 3.25, CORAL, i === 0); });
  line(s, 6.525, 4.05, 6.525, 4.42, AMBER, true); s.addText("Send for review", { shape: pres.ShapeType.roundRect, x: 5.0, y: 4.45, w: 3.05, h: 0.46, rectRadius: 0.08, fill: { color: AMBER }, line: { color: AMBER, width: 0 }, color: INK, bold: true, fontSize: 16, align: "center", valign: "middle", margin: 0 });
  T(s, "Other checks: GSTIN check digit, tax split, line items, tax type against state, date.", 8.95, 4.4, 3.78, 0.5, { fontSize: 12, color: MIST });
  [["accept_green", GREEN, "Accept", M.status.ACCEPT, "Two or more readings agree, none abstains and every check that applies passes."], ["review_amber", AMBER, "Send for review", M.status.SEND_FOR_REVIEW, "There is a value, but something disagrees or no check can support it."], ["abstain_coral", CORAL, "Abstain", M.status.ABSTAIN, "No reading gives a value. The field stays blank, with the reason."]].forEach(([i, c, h, v, d], j) => {
    const x = X + j * 4.11; box(s, x, 5.25, 3.91, 1.5, PANEL); icon(s, i, x + 0.2, 5.45, 0.32); T(s, h, x + 0.64, 5.45, 2.1, 0.32, { fontSize: 16, bold: true, color: c, valign: "middle" }); T(s, n(v), x + 2.6, 5.4, 1.13, 0.4, { fontSize: 20, bold: true, color: IVORY, align: "right", valign: "middle" }); T(s, d, x + 0.2, 5.93, 3.55, 0.75, { fontSize: 13, color: IVORY });
  });
}

// ---- 7 method ----
{
  const s = slide("Content light", "The evidence", "Designed to be tested, not just demonstrated.", "Protocol locked on 21 December, before the first Patram run; later changes are dated in docs/EXPERIMENTS.md. Status on 27 December 2026.");
  const H = (t, o = {}) => ({ text: t, options: { bold: true, fontSize: 12, color: SLATE, border: [{ type: "none" }, { type: "none" }, { pt: 1.5, color: "101815" }, { type: "none" }], ...o } });
  const sp = M.splits, RC = M.receipts.systems, L = (t, o = {}) => ({ text: t, options: { fontSize: 12, color: INK, border: [{ type: "none" }, { type: "none" }, { pt: 0.75, color: RULE }, { type: "none" }], ...o } });
  const done = { color: DEEP, bold: true }, wait = { color: "8A4B00", bold: true };
  const R = (a, c, b, d, e, st) => [L(a, { bold: true }), L(n(c), { align: "center", bold: true }), L(b), L(d), L(e, st)];
  s.addTable([[H("Set"), H("Pages", { align: "center" }), H("What is in it"), H("Used to"), H("Status")],
    R("Development", sp.dev.n, "4 layouts", "Write the prompts", "20 used in pilot", done), R("Calibration", sp.calib.n, "Same 4 layouts", "Choose the rules", "Scored", done),
    R("Certification 1", sp.certify.n, "Same layouts, new invoices", "Test the rules, once", "Not passed", { color: "A3261A", bold: true }), R("Certification 2", sp.certify2.n, "400 more new invoices", "Test stricter rules, once", "Passed", done), R("Held-out", sp.test_heldout.n, "2 layouts never seen", "Test new designs", `${M.unseen_layouts.systems.satyapan.unsafe} unsafe`, wait),
    R("Stress", sp.stress.n, "Hard cases only", "Find where it breaks", "0 unsafe", done), R("CORD receipts", 100, "Real, public (CC-BY-4.0)", "Test real photographs", `${RC.satyapan.unsafe} unsafe`, { color: "A3261A", bold: true })],
  { x: X, y: 1.55, w: 8.25, colW: [1.55, 0.75, 2.4, 2.05, 1.5], rowH: [0.34, 0.39, 0.39, 0.39, 0.39, 0.39, 0.39, 0.39], margin: [0.03, 0.02, 0.03, 0.04], valign: "middle", objectName: "Test sets" });
  T(s, "The pass mark, fixed beforehand", 9.3, 1.6, 3.43, 0.28, { bold: true, color: DEEP });
  T(s, runs(["0 unsafe", { fontSize: 32, bold: true, color: INK, breakLine: true }], ["in at least 299 new invoices", { fontSize: 15, bold: true, color: INK }]), 9.3, 1.93, 3.43, 0.9);
  T(s, "Only then can we say, with 95% confidence, that at most 1% of invoices contain an unsafe accepted field. The first attempt had 2 in 400 and failed. The second had 0 in 400.", 9.3, 2.95, 3.43, 1.15, { fontSize: 13, color: SLATE });
  T(s, "Same stored answers for every system: raw Patram, its own abstention, its confidence, two-read agreement, and Satyapan with each part removed.", 9.3, 4.2, 3.43, 0.9, { fontSize: 12, color: SLATE });
  T(s, "What the synthetic invoices are made to go wrong on", X, 5.0, 8, 0.28, { bold: true, color: INK });
  [["blur", "Blur"], ["skew", "Tilt"], ["shadow", "Shadow"], ["covered", "Covered value"], ["handwritten", "Handwriting"], ["wrong_document", "Wrong document"]].forEach(([f, l], i) => { const x = X + i * 1.52; s.addImage({ path: A(`graphics/hard_${f}.png`), x, y: 5.37, w: 1.4, h: 0.868, altText: `Synthetic invoice: ${l}` }); s.addShape(pres.ShapeType.rect, { x, y: 5.37, w: 1.4, h: 0.868, fill: { type: "none" }, line: { color: RULE, width: 0.75 } }); T(s, l, x, 6.3, 1.45, 0.24, { fontSize: 11, color: SLATE }); });
  T(s, "And missing fields, amounts that conflict, invalid GSTINs, blank pages and hidden instructions to the AI.", 9.85, 5.35, 2.88, 1.2, { fontSize: 13, color: SLATE });
}

// ---- 8 results ----
{
  const s = slide("Content dark", "The evidence", "Show the evidence. Measure the trade-offs.", `Data: second certification, 400 synthetic invoices unseen when the rules were frozen, ${n(F.systems.satyapan.of)} values in five fields. Scored once; stored in results/certify2.`);
  const axis = () => ({ catAxisLabelColor: IVORY, catAxisLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", dataLabelColor: IVORY, dataLabelFontSize: 14, dataLabelFontBold: true, dataLabelFontFace: "+mn-lt", showLegend: false });
  T(s, "Unsafe values accepted", X, 1.55, 6, 0.3, { fontSize: 16, bold: true, color: IVORY }); T(s, `400 unseen invoices. In brackets: values accepted, of ${n(F.systems.satyapan.of)}`, X, 1.87, 6, 0.25, { fontSize: 12, color: MIST });
  const R1 = F.systems, ST = M.stress_test.systems, near = Math.round(R1.satyapan.accepted / 25) * 25;
  const rows = [["One Patram reading", R1.one_read], ["Two readings agree", R1.two_reads], ["Without invoice checks", R1.no_checks], ["Satyapan", R1.satyapan]];
  s.addChart(pres.charts.BAR, [{ name: "Unsafe values accepted", labels: rows.map(([l, v]) => `${l} (${n(v.accepted)})`), values: rows.map((r) => r[1].unsafe) }], { x: X, y: 2.2, w: 6.0, h: 3.0, layout: { x: 0.43, y: 0.0, w: 0.52, h: 0.98 }, barDir: "bar", catAxisOrientation: "maxMin", chartColors: [COLORS.accent3, COLORS.accent3, COLORS.accent3, COLORS.accent1], barGapWidthPct: 60, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", catAxisLineShow: false, valAxisHidden: true, valAxisMinVal: 0, valAxisMaxVal: 380, valGridLine: { style: "none" }, catGridLine: { style: "none" }, altText: "Bar chart of unsafe accepted values for four systems", ...axis() });
  T(s, "Could we simply trust Patram\u2019s confidence?", 7.0, 1.55, 5.73, 0.3, { fontSize: 16, bold: true, color: IVORY }); T(s, "Unsafe values among the most confident answers", 7.0, 1.87, 5.73, 0.25, { fontSize: 12, color: MIST });
  const curve = [[0, 0], ...F.confidence_curve], labels = curve.map(([a]) => n(a));
  s.addChart([{ type: pres.charts.LINE, data: [{ name: "Patram, most confident first", labels, values: curve.map((c) => c[1]) }], options: { chartColors: [COLORS.accent3], lineSize: 3, lineDataSymbol: "none" } },
    { type: pres.charts.LINE, data: [{ name: `Patram at ${n(R1.satyapan.accepted)}`, labels, values: curve.map(([a, u]) => (a === near ? u : null)) }], options: { chartColors: [COLORS.accent3], lineSize: 0, lineDataSymbol: "circle", lineDataSymbolSize: 12 } },
    { type: pres.charts.LINE, data: [{ name: `Satyapan, ${n(R1.satyapan.accepted)} accepted`, labels, values: curve.map(([a]) => (a === near ? R1.satyapan.unsafe : null)) }], options: { chartColors: [COLORS.accent1], lineSize: 0, lineDataSymbol: "circle", lineDataSymbolSize: 12 } }],
  { x: 6.9, y: 2.2, w: 5.9, h: 3.0, layout: { x: 0.09, y: 0.03, w: 0.88, h: 0.74 }, catAxisLabelFrequency: 8, valAxisLabelColor: IVORY, valAxisLabelFontSize: 12, valAxisLabelFontFace: "+mn-lt", valGridLine: { color: "33423B", size: 0.75 }, catGridLine: { style: "none" }, valAxisMinVal: 0, valAxisMaxVal: 350, valAxisMajorUnit: 50, valAxisLineShow: false, showCatAxisTitle: true, catAxisTitle: "Values accepted", catAxisTitleColor: COLORS.accent5, catAxisTitleFontSize: 12, catAxisTitleFontFace: "+mn-lt", altText: `Line chart: unsafe values rise to ${R1.one_read.unsafe} as more of Patram's answers are accepted; Satyapan accepts ${n(R1.satyapan.accepted)} with ${R1.satyapan.unsafe} unsafe`, ...axis() });
  T(s, `Patram\u2019s top ${n(R1.satyapan.accepted)}: ${F.unsafe_among_most_confident} unsafe`, 8.0, 2.92, 2.95, 0.25, { fontSize: 13, bold: true, color: CORAL, align: "right" }); T(s, `Satyapan: ${R1.satyapan.unsafe} unsafe`, 10.95, 4.12, 1.8, 0.25, { fontSize: 13, bold: true, color: GREEN });
  [["What it cost", IVORY, PANEL, `${F.correct_values_held_for_review} correct values were also sent to a person. It accepted 63% of these values, or 39% counting all eight fields.`], ["Certification: passed", GREEN, PANEL, `${R1.satyapan.invoices_with_unsafe} of 400 invoices unsafe: at most ${(100 * F.upper95).toFixed(2)}%, with 95% confidence. Our limit is 1%. An earlier try had 2.`], ["Stress test: 0 unsafe", GREEN, PANEL, `140 difficult documents. One reading let ${ST.one_read.unsafe} unsafe values through. Satyapan accepted ${ST.satyapan.accepted} of ${ST.satyapan.of}, all safe.`]].forEach(([h, c, f, d], i) => { const x = X + i * 4.11; box(s, x, 5.42, 3.91, 1.35, f); T(s, h, x + 0.2, 5.57, 3.5, 0.28, { fontSize: 15, bold: true, color: c }); T(s, d, x + 0.2, 5.92, 3.55, 0.8, { fontSize: 13, color: IVORY }); });
  if (!F.passed || ST.satyapan.unsafe || Math.round(100 * R1.satyapan.accepted / R1.satyapan.of) !== 63) throw new Error("the cards on slide 8 are out of date");
}

// ---- 9 use and limits ----
{
  const s = slide("Content light", "Where it stands", "Built for practical document workflows.", "Left: the running application, synthetic invoice calib-0017, whose place of supply is not printed. We have no customers or field results and claim none.");
  T(s, "For small businesses, accountants and accounts-payable teams who key in purchase invoices: spend attention on the fields that need it, and know why.", X, 1.42, 12.1, 0.55, { fontSize: 16, color: SLATE });
  box(s, X, 2.25, 4.7, 3.19, WHITE, { line: RULE });
  s.addImage({ path: A("screenshots/abstain_place_of_supply.png"), x: X + 0.08, y: 2.33, w: 4.54, h: 3.027, altText: "The review desk: place of supply has no value because it is not on the page" });
  T(s, "Not on the page, so no value and no guess.", X, 5.67, 4.7, 0.3, { bold: true, color: INK });
  T(s, "A person decides. Every correction is saved.", X, 6.0, 4.7, 0.3, { color: SLATE });
  const col = (x, w, h, c, ic, items) => { icon(s, ic, x, 2.27, 0.3); T(s, h, x + 0.42, 2.25, w - 0.42, 0.34, { fontSize: 18, bold: true, color: c, valign: "middle" }); T(s, list(items, { paraSpaceAfter: 9 }), x, 2.82, w, 3.9, { color: INK }); };
  col(5.75, 3.25, "Working today", DEEP, "accept_deep", ["Patram reads GST invoice images in English", "Eight fields, line items, eleven checks", "Reasons and all readings shown for each field", "Confirm, correct and download the result", "Review desk online, with stored answers", "Accepts a value by itself only under the rules that passed"]);
  col(9.45, 3.28, "Not done yet", "8A4B00", "later_brown", ["New invoices: a command is built, but not yet run live; the app has no upload", `Not safe on real receipts: ${M.receipts.systems.satyapan.unsafe} of ${M.receipts.systems.satyapan.accepted} accepted values were unsafe`, `Unseen layouts: ${M.unseen_layouts.systems.satyapan.unsafe} unsafe, but only 21% accepted. Real invoices: not tested`, "Invoices of several pages, other languages", "Registry lookup, fraud or tax-credit decisions: out of scope", "For production: hosted GPU, sign-in, audit log"]);
  line(s, 9.22, 2.25, 9.22, 6.75, RULE, false, 1);
}

// ---- 10 close ----
{
  const s = slide("Statement", "Where it stands", runs(["Patram reads the page.", { breakLine: true, color: IVORY }], ["Satyapan verifies the evidence.", { color: GREEN }]));
  s.addImage({ path: A("graphics/logo.png"), x: X, y: 0.72, w: 0.52, h: 0.52, altText: "Satyapan logo" });
  T(s, "Satyapan", X + 0.68, 0.72, 3, 0.52, { fontSize: 20, bold: true, color: IVORY, valign: "middle" });
  T(s, runs(["Know when to trust. ", { color: IVORY }], ["Know when not to guess.", { color: IVORY }]), X, 3.65, 10, 0.4, { fontSize: 20 });
  [["Track 3", "Zero Silent Errors", null], ["Try it online", "Open the review desk", "https://priyansh2308-satyapan.static.hf.space"], ["Code, data and evaluation", "github.com/priyansh-narang2308/satyapan", "https://github.com/priyansh-narang2308/satyapan"], ["Film of the working app", "youtu.be/Z4pcFGWHEAY", "https://youtu.be/Z4pcFGWHEAY"]].forEach(([a, b, u], i) => { const x = [X, 3.0, 5.75, 10.35][i], w = [2.2, 2.6, 4.4, 2.75][i]; T(s, a, x, 5.95, w, 0.28, { fontSize: 13, color: MIST }); T(s, u ? [{ text: b, options: { hyperlink: { url: u }, color: IVORY } }] : b, x, 6.27, w, 0.32, { fontSize: 14, bold: true, color: IVORY }); });
}

// ---- a plain workbook behind each chart, rebuilt from the chart's own data (Keynote rejects the one pptxgenjs embeds) ----
async function workbook(chartXml) {
  const cells = {}, col = (c) => [...c].reduce((a, ch) => a * 26 + ch.charCodeAt(0) - 64, 0);
  for (const [, c, r, body] of chartXml.matchAll(/<c:f>Sheet1!\$([A-Z]+)\$(\d+)(?::\$[A-Z]+\$\d+)?<\/c:f>([\s\S]*?)<\/c:(?:strRef|numRef)>/g)) {
    const num = body.includes("numCache");
    for (const [, i, v] of body.matchAll(/<c:pt idx="(\d+)"><c:v>([^<]*)<\/c:v>/g)) if (v !== "") (cells[+r + +i] ??= {})[c] = num ? `<c r="${c}${+r + +i}"><v>${v}</v></c>` : `<c r="${c}${+r + +i}" t="inlineStr"><is><t>${v}</t></is></c>`;
  }
  const rows = Object.keys(cells).map(Number).sort((a, b) => a - b).map((r) => `<row r="${r}">${Object.keys(cells[r]).sort((a, b) => col(a) - col(b)).map((c) => cells[r][c]).join("")}</row>`).join("");
  const X = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>', P = "http://schemas.openxmlformats.org/package/2006", O = "http://schemas.openxmlformats.org/officeDocument/2006/relationships", S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", T = "application/vnd.openxmlformats-officedocument.spreadsheetml", z = new JSZip(), put = (n, x) => z.file(n, X + x, { createFolders: false });
  put("[Content_Types].xml", `<Types xmlns="${P}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="${T}.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="${T}.worksheet+xml"/></Types>`);
  put("_rels/.rels", `<Relationships xmlns="${P}/relationships"><Relationship Id="rId1" Type="${O}/officeDocument" Target="xl/workbook.xml"/></Relationships>`);
  put("xl/workbook.xml", `<workbook xmlns="${S}" xmlns:r="${O}"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>`);
  put("xl/_rels/workbook.xml.rels", `<Relationships xmlns="${P}/relationships"><Relationship Id="rId1" Type="${O}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>`);
  put("xl/worksheets/sheet1.xml", `<worksheet xmlns="${S}"><sheetData>${rows}</sheetData></worksheet>`);
  return z.generateAsync({ type: "nodebuffer", compression: "DEFLATE" });
}

// ---- write, then put our colours in the theme (pptxgenjs cannot) ----
(async () => {
  await pres.writeFile({ fileName: OUT });
  const zip = await JSZip.loadAsync(fs.readFileSync(OUT)), f = "ppt/theme/theme1.xml"; let x = await zip.file(f).async("string");
  const names = ["dk1", "lt1", "dk2", "lt2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"];
  x = x.replace(/<a:clrScheme[\s\S]*?<\/a:clrScheme>/, `<a:clrScheme name="Satyapan">${names.map((k) => `<a:${k}><a:srgbClr val="${COLORS[k]}"/></a:${k}>`).join("")}</a:clrScheme>`);
  zip.file(f, x);
  const flat = new JSZip(); // without folder entries, which some cloud services reject
  for (const e of Object.values(zip.files)) {
    if (e.dir) continue;
    let b = await e.async("nodebuffer");
    const book = e.name.match(/embeddings\/.*?(\d+)\.xlsx$/);
    if (book) b = await workbook((await zip.file(`ppt/charts/chart${book[1]}.xml`).async("string")).replace(/multiLvlStr/g, "str"));
    if (/slides\/_rels\//.test(e.name)) b = b.toString().replace(/Target="\/ppt\//g, 'Target="../');
    if (/charts\/chart\d+\.xml$/.test(e.name)) b = b.toString().replace(/multiLvlStr/g, "str").replace(/<\/?c:lvl>/g, "").replace(/<c:pt idx="\d+"><c:v><\/c:v><\/c:pt>/g, "").replace('roundedCorners val="1"', 'roundedCorners val="0"');
    flat.file(e.name, b, { createFolders: false });
  }
  fs.writeFileSync(OUT, await flat.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  fs.writeFileSync(path.join(__dirname, "SPEAKER_NOTES.md"), `# Speaker notes\n\nWritten by \`generate_deck.js\` from \`notes.js\`; the same text is in the notes pane of the PowerPoint file. About five minutes in all.\n\n` + NOTES.map((N, i) => `## ${i + 1}. ${N.title}\n\n**Purpose.** ${N.purpose}\n\n**The one message.** ${N.message}\n\n**Say.** ${N.say}\n\n**Transition.** ${N.next}\n\n**Technical detail**\n\n${N.detail.map((d) => "- " + d).join("\n")}\n\n**Likely questions**\n\n${N.qa.map(([q, a]) => `- *${q}* ${a}`).join("\n")}\n`).join("\n"));
  console.log("wrote", OUT, (fs.statSync(OUT).size / 1e6).toFixed(1), "MB");
})();
