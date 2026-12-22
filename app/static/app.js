"use strict";
// Text from pages and from the model is untrusted: it is only ever inserted as text, never as HTML.
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids.filter((k) => k != null)); return n; };
const NAMES = { supplier_gstin: "Supplier GSTIN", buyer_gstin: "Buyer GSTIN", invoice_number: "Invoice number", invoice_date: "Invoice date",
  place_of_supply: "Place of supply", taxable_value: "Taxable value", total_tax: "Total tax", total_amount: "Total amount" };
const MONEY = new Set(["taxable_value", "total_tax", "total_amount"]);
const READS = { kv_schema: "Whole-invoice read", ocr3_targeted: "Read of this field alone", ocr3_crop: "Enlarged read" };
const CHECKS = { supplier_gstin_checksum: "GSTIN check digit", buyer_gstin_checksum: "GSTIN check digit", supplier_gstin_structure: "GSTIN format",
  buyer_gstin_structure: "GSTIN format", buyer_differs_from_supplier: "Buyer and supplier differ", date_plausible: "Date is plausible",
  total_equals_taxable_plus_tax: "Taxable value plus tax equals total", words_equal_figures: "Amount in words matches figures",
  tax_equals_components: "CGST, SGST and IGST add up to total tax", taxable_equals_line_items: "Line items add up to taxable value",
  tax_regime_consistent: "Kind of tax fits the states" };
const ABST = { blurred: "it looked blurred", occluded: "it was covered", missing: "it was not on the page", conflict: "the page contradicts itself", ambiguous: "it was unclear", other: "Patram was not sure", absent: "" };
const S = { split: null, doc: null, id: null, open: null, states: {}, calibrated: false };

const api = async (path, opt) => {
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : "The request failed. Try again.");
  return j;
};
const url = (tail = "") => `/api/sets/${encodeURIComponent(S.split)}/documents/${encodeURIComponent(S.id)}${tail}`;
let timer;
const toast = (t) => { $("toast").textContent = t; clearTimeout(timer); timer = setTimeout(() => { $("toast").textContent = ""; }, 6000); };
const guard = (fn) => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message); } };
const notice = (t) => { $("notice").textContent = t; $("notice").hidden = !t; $("main").hidden = !!t; };

const show = (f, v) => {
  if (v == null) return null;
  if (MONEY.has(f)) return "₹" + Number(v).toLocaleString("en-IN", { minimumFractionDigits: 2 });
  if (f === "place_of_supply") return `${S.states[v] || "Unknown state"} (${v})`;
  if (f === "invoice_date") return new Date(v + "T00:00").toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
  return v;
};
const checkName = (n) => CHECKS[n.replace("(supporting)", "")] || n;
const reason = (r) => {
  const i = r.indexOf(":"), k = i < 0 ? r : r.slice(0, i), v = i < 0 ? "" : r.slice(i + 1);
  const because = v.split(",").map((x) => ABST[x]).filter(Boolean).join(" and ");
  return { candidate_is_only_a_best_guess: "This is only Patram's best guess.", reads_disagree: "Patram's reads disagree.",
    some_read_abstained: "One read gave no answer" + (because ? ` because ${because}.` : "."), some_read_found_nothing: "One read found nothing.",
    fewer_than_two_independent_reads: "Fewer than two reads support this value.", check_failed: `Failed check: ${checkName(v)}.`,
    document_is_not_a_tax_invoice: "This is not a tax invoice.", instructions_on_page_require_three_agreeing_reads: "The page contains instructions, so three matching reads are needed.",
    risk_model_not_calibrated: "Passed every check. Automatic acceptance is off until calibration is done.",
    no_read_produced_a_value: "Patram gave no value" + (because ? ` because ${because}.` : "."), all_gates_passed: "Passed every check." }[k]
    || (r.startsWith("risk ") ? (r.includes("≤") ? "Estimated risk is below the limit." : "Estimated risk is above the limit.") : r);
};

const waiting = (f) => f.reasons.includes("risk_model_not_calibrated");

function pill(f) {
  if (f.review) return ["ok", { confirm: "Confirmed", correct: "Corrected", not_on_document: "Not on page" }[f.review.action]];
  if (waiting(f)) return ["none", "Checks passed"];
  return { ACCEPT: ["ok", "Accepted"], SEND_FOR_REVIEW: ["chk", "Review"], ABSTAIN: ["chk", "No value"] }[f.status];
}

function details(f) {
  const box = el("div", { className: "body" });
  const t = el("table");
  for (const o of f.observations) {
    const how = (READS[o.operation] || o.operation) + (o.region ? (o.region.startsWith("top") ? ", top half" : ", bottom half") : "");
    t.append(el("tr", {}, el("td", { textContent: how }), el("td", { className: "raw", textContent: o.raw ?? "nothing" })));
  }
  const list = el("ul", { className: "checks" });
  for (const c of f.checks.filter((c) => !c.name.endsWith("(supporting)")))
    list.append(el("li", {}, el("b", { className: c.passed === true ? "good" : c.passed === false ? "bad" : "", textContent: c.passed === true ? "Passed" : c.passed === false ? "Failed" : "Not run" }), el("span", { textContent: checkName(c.name) })));
  box.append(el("h3", { textContent: "What Patram wrote" }), t);
  if (list.children.length) box.append(el("h3", { textContent: "Checks" }), list);
  const act = el("div", { className: "do" });
  const btn = (label, fn, cls = "") => el("button", { type: "button", textContent: label, className: cls, onclick: fn });
  if (f.candidate != null) act.append(btn("Confirm value", () => save(f.field, "confirm"), waiting(f) ? "main" : ""));
  act.append(btn("Correct it", () => {
    const input = el("input", { value: f.review?.value ?? f.candidate ?? "", ariaLabel: `Correct ${NAMES[f.field]}`, maxLength: 200 });
    const form = el("form", {}, input, el("button", { className: "main", textContent: "Save" }));
    form.onsubmit = (e) => { e.preventDefault(); save(f.field, "correct", input.value); };
    act.replaceChildren(form); input.focus(); input.select();
  }, waiting(f) ? "" : "main"), btn("Not on the page", () => save(f.field, "not_on_document")));
  box.append(act);
  return box;
}

function draw() {
  const d = S.doc, left = d.fields.filter((f) => f.status !== "ACCEPT" && !f.review).length;
  const bad = d.fields.filter((f) => f.status !== "ACCEPT" && !f.review && !waiting(f)).length;
  $("summary").textContent = !left ? "All fields are settled" : bad ? `${bad} of ${d.fields.length} fields have a problem` : `No problems found. ${left} to confirm`;
  const al = $("alerts"); al.replaceChildren();
  if (d.instructions_found.length) al.append(el("div", { className: "alert" }, "This page contains text that reads like an instruction. Check every value against the page.", el("q", { textContent: d.instructions_found.join(" ") })));
  if (d.doc_type.is_tax_invoice === false) al.append(el("div", { className: "alert", textContent: `Patram says this is not a tax invoice${d.doc_type.title ? `: "${d.doc_type.title}"` : ""}.` }));
  if (!S.calibrated) al.append(el("div", { className: "alert calm", textContent: "Automatic acceptance is off until calibration is done, so a person confirms every value." }));
  $("fields").replaceChildren(...d.fields.map((f) => {
    const v = f.review ? f.review.value : f.candidate, open = S.open === f.field, [cls, label] = pill(f);
    const row = el("button", { type: "button", className: "row", ariaExpanded: String(open), onclick: () => { S.open = open ? null : f.field; draw(); document.querySelector(`[data-f="${f.field}"]`).focus(); } },
      el("span", { className: "name", textContent: NAMES[f.field] }), el("span", { className: v == null ? "value empty" : "value", textContent: show(f.field, v) ?? "No value" }), el("span", { className: "pill " + cls, textContent: label }));
    row.dataset.f = f.field;
    const li = el("li", {}, row);
    if (!f.review && f.status !== "ACCEPT" && (!waiting(f) || open)) li.append(el("p", { className: "why", textContent: f.reasons.map(reason).join(" ") }));
    if (d.answers) {
      const a = d.answers[f.field], same = a.truth === v;
      const text = same ? "Matches the answer key" : `Answer key: ${show(f.field, a.truth) ?? "not on the page"}`;
      li.append(el("p", { className: "key " + (same ? "good" : "bad"), textContent: text + (a.expected === "ACCEPT" || (same && v == null) ? "." : ". This field should go to a person.") }));
    }
    if (open) li.append(details(f));
    return li;
  }));
  const q = d.quality;
  $("page-facts").replaceChildren(...[`Title: ${d.doc_type.title ?? "none"}`, `Readable: ${q.patram_readable === true ? "yes" : q.patram_readable === false ? "no" : "no answer"}`,
    `Problems reported: ${q.patram_problems?.join(", ") || "none"}`, `Tilt measured: ${Math.abs(q.skew_deg).toFixed(1)}°`].map((t) => el("p", { textContent: t })));
  $("export-note").textContent = left ? `${left} open fields will have no value.` : "";
}

const save = guard(async (field, action, value) => {
  const r = await api(url("/reviews"), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ field, action, value }) });
  S.doc.fields.find((f) => f.field === field).review = r;
  const todo = S.doc.fields.filter((f) => f.status !== "ACCEPT" && !f.review), next = todo.find((f) => !waiting(f)) || todo[0];
  S.open = next ? next.field : null;
  draw(); toast(r.warning || `${NAMES[field]} saved.`);
  document.querySelector(`[data-f="${S.open || field}"]`).focus({ preventScroll: false });
  await queue();
});

async function queue() {
  const docs = await api(`/api/sets/${encodeURIComponent(S.split)}/documents`);
  $("queue-title").textContent = `${docs.length} invoices`;
  $("queue").replaceChildren(...docs.map((d) => {
    const b = el("button", { type: "button", onclick: guard(() => openDoc(d.doc_id)) }, d.doc_id,
      el("span", { className: d.problems ? "flag" : "", textContent: !d.open ? "Done" : d.problems ? `${d.problems} problem${d.problems > 1 ? "s" : ""}` : "Confirm" }));
    if (d.doc_id === S.id) b.setAttribute("aria-current", "true");
    return el("li", {}, b);
  }));
  return docs;
}

async function openDoc(id) {
  S.id = id; S.open = null;
  const doc = await api(url());
  if ($("answers").checked) doc.answers = await api(url("/answers"));
  if (S.id !== id) return;
  S.doc = doc;
  $("image").src = url("/image"); $("image").alt = `Invoice ${id}`; $("doc-name").textContent = id; $("tray").scrollTo(0, 0);
  for (const b of $("queue").querySelectorAll("button")) b.firstChild.data === id ? b.setAttribute("aria-current", "true") : b.removeAttribute("aria-current");
  draw();
}

async function openSplit(split) {
  S.split = split;
  const docs = await queue();
  notice("");
  if (docs.length) { await openDoc(docs[0].doc_id); await queue(); } else notice("This set has no invoices yet.");
}

guard(async () => {
  $("zoom").onclick = () => { const on = $("tray").classList.toggle("actual"); $("zoom").setAttribute("aria-pressed", on); $("zoom").textContent = on ? "Fit to width" : "Actual size"; };
  $("answers").onchange = guard(async () => { S.doc.answers = $("answers").checked ? await api(url("/answers")) : null; draw(); });
  $("export").onclick = guard(async () => {
    const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(await api(url("/export")), null, 2)], { type: "application/json" })), download: `${S.id}.json` });
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  const s = await api("/api/status");
  S.states = s.states; S.calibrated = s.calibrated;
  $("source").textContent = s.is_patram ? `Read by Patram 1.5, revision ${s.source.revision.slice(0, 8)}` : `Not Patram: these reads come from "${s.source.model}"`;
  $("source").classList.toggle("warn", !s.is_patram);
  $("split").replaceChildren(...s.splits.map((x) => el("option", { value: x, textContent: x })));
  $("split").onchange = guard(() => openSplit($("split").value));
  if (!s.splits.length) return notice(s.hidden_splits.length ? "Only test sets have been read so far. They stay hidden until they have been evaluated." : "No invoices have been read yet. Run Patram on a set first, then reload this page.");
  await openSplit(s.splits[0]).catch((e) => { notice(e.message); });
})();
