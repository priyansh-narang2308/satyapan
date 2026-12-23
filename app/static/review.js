"use strict";
// Text from pages and from the model is untrusted: it is only ever inserted as text, never as HTML.
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids.filter((k) => k != null)); return n; };
const NAMES = { supplier_gstin: "Supplier GSTIN", buyer_gstin: "Buyer GSTIN", invoice_number: "Invoice number", invoice_date: "Invoice date",
  place_of_supply: "Place of supply", taxable_value: "Taxable value", total_tax: "Total tax", total_amount: "Total amount" };
const MONEY = new Set(["taxable_value", "total_tax", "total_amount"]);
const READS = { kv_schema: "Whole invoice", ocr3_targeted: "Field alone", ocr3_crop: "Enlarged" };
const SETS = { dev: "Development", calib: "Calibration", certify: "Certification, first attempt", certify2: "Certification, second attempt", test_heldout: "New layouts", stress: "Stress test" };
const CHECKS = { supplier_gstin_checksum: "GSTIN check digit", buyer_gstin_checksum: "GSTIN check digit", supplier_gstin_structure: "GSTIN format",
  buyer_gstin_structure: "GSTIN format", buyer_differs_from_supplier: "Buyer and supplier differ", date_plausible: "Date is plausible",
  total_equals_taxable_plus_tax: "Taxable value plus tax equals total", words_equal_figures: "Amount in words matches figures",
  tax_equals_components: "CGST, SGST and IGST add up to total tax", taxable_equals_line_items: "Line items add up to taxable value",
  tax_regime_consistent: "Kind of tax fits the states" };
const ABST = { blurred: "it looked blurred", occluded: "it was covered", missing: "it was not on the page", conflict: "the page contradicts itself", ambiguous: "it was unclear", other: "Patram was not sure", absent: "" };
const S = { split: null, doc: null, id: null, open: null, states: {}, calibrated: false, all: false, zoom: 0 };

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
    waiting_for_certification: "Passed every check. Automatic acceptance is off until certification is done.",
    field_has_no_cross_check: "Printed only once, so nothing on the page can confirm it.", a_related_check_failed: "A related check failed.",
    no_check_confirms_this_amount: "No check on the page confirms this amount.",
    tax_differs_from_its_components: "Total tax does not equal CGST, SGST and IGST exactly.",
    another_amount_is_in_doubt: "Another amount on this invoice is in doubt.",
    title_is_not_tax_invoice: "The title does not say this is a tax invoice.", all_checks_passed: "Passed every check.",
    no_read_produced_a_value: "Patram gave no value" + (because ? ` because ${because}.` : "."), all_gates_passed: "Passed every check." }[k]
    || (r.startsWith("risk ") ? (r.includes("≤") ? "Estimated risk is below the limit." : "Estimated risk is above the limit.") : r);
};

const waiting = (f) => f.reasons.length === 1 && ["waiting_for_certification", "field_has_no_cross_check"].includes(f.reasons[0]);

const ICONS = { ok: "M3 8.500l3.200 3.200L13 4.800", bad: "M4 4l8 8M12 4l-8 8", warn: "M8 2.500L14.500 13.500h-13zM8 7v3", down: "M4 6l4 4 4-4", skip: "M4 8h8" };
const icon = (name) => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  s.setAttribute("viewBox", "0 0 16 16"); s.setAttribute("aria-hidden", "true"); p.setAttribute("d", ICONS[name]); s.append(p); return s; };

// Marks the characters of a read that differ from the suggested value (longest common subsequence).
function marked(raw, want) {
  const a = [...raw], b = [...want], L = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0)), out = [];
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) L[i][j] = a[i] === b[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  for (let i = 0, j = 0; i < a.length; i++) {
    while (j < b.length && a[i] !== b[j] && L[i][j + 1] >= L[i + 1][j] && L[i][j + 1] === L[i][j]) j++;
    if (j < b.length && a[i] === b[j]) { out.push(a[i]); j++; } else out.push(/\s/.test(a[i]) ? a[i] : el("mark", { textContent: a[i] }));
  }
  return out;
}

function details(f) {
  const box = el("div", { className: "body" }), reads = el("dl", { className: "reads" });
  for (const o of f.observations) {
    const half = o.region ? (o.region.startsWith("top") ? ", top half" : ", bottom half") : "";
    const dd = el("dd"), raw = o.raw ?? "Nothing";
    if (raw.length > 40 || o.raw == null) { dd.className = "prose"; dd.textContent = raw; }
    else if (f.candidate && (f.field.endsWith("gstin") || f.field === "invoice_number")) dd.append(...marked(raw, f.candidate));
    else dd.textContent = raw;
    reads.append(el("div", { className: o.operation }, el("dt", { textContent: (READS[o.operation] || o.operation) + half }), dd));
  }
  box.append(reads);
  const list = el("ul", { className: "checks" }), rank = (c) => (c.passed === false ? 0 : c.passed ? 1 : 2);
  for (const c of f.checks.filter((c) => !c.name.endsWith("(supporting)")).sort((a, b) => rank(a) - rank(b))) {
    const [cls, say] = [["bad", "Failed: "], ["good", ""], ["skip", "Could not check: "]][rank(c)];
    list.append(el("li", { className: cls }, icon(cls === "good" ? "ok" : cls), el("span", { textContent: say + checkName(c.name) + (c.name === "words_equal_figures" && S.doc.quality.words_amount ? `. The words say ${show("total_amount", S.doc.quality.words_amount)}` : "") })));
  }
  if (list.children.length) box.append(list);
  const act = el("div", { className: "do" });
  const btn = (label, fn, main) => el("button", { type: "button", textContent: label, className: main ? "btn main" : "btn", onclick: fn });
  const buttons = () => {
    act.replaceChildren();
    if (f.candidate != null) act.append(btn("Confirm value", () => save(f.field, "confirm"), waiting(f)));
    act.append(btn("Correct it", edit), btn("Not on the page", () => save(f.field, "not_on_document")));
  };
  const edit = () => {
    const input = el("input", { id: "fix", value: f.review?.value ?? f.candidate ?? "", maxLength: 200, autocomplete: "off", spellcheck: false }), err = el("p", { className: "err", role: "alert" });
    const form = el("form", {}, el("label", { htmlFor: "fix", textContent: `${NAMES[f.field]} as printed on the invoice` }), input,
      el("button", { className: "btn main", textContent: "Save" }), btn("Cancel", () => { buttons(); act.querySelector("button").focus(); }), err);
    form.onsubmit = async (e) => { e.preventDefault(); err.textContent = ""; try { await store(f.field, "correct", input.value); } catch (x) { err.textContent = x.message; input.focus(); } };
    act.replaceChildren(form); input.focus(); input.select();
  };
  buttons(); box.append(act);
  return box;
}

const DONE = { confirm: "Confirmed", correct: "Corrected", not_on_document: "Not on the page" };

function field(f, answers) {
  const v = f.review ? f.review.value : f.candidate, open = S.open === f.field;
  const row = el("button", { type: "button", className: "row", ariaExpanded: String(open), onclick: () => { S.open = open ? null : f.field; draw(); focusField(f.field); } },
    el("span", { className: "name", textContent: NAMES[f.field] + (f.review ? `, ${DONE[f.review.action].toLowerCase()}` : "") }),
    el("span", { className: v == null ? "value empty" : "value", textContent: show(f.field, v) ?? "No value" }), icon("down"));
  row.dataset.f = f.field;
  const line = el("div", { className: "line" }, row);
  if (!open && !f.review && waiting(f)) line.append(el("button", { type: "button", className: "quick", textContent: "Confirm", ariaLabel: `Confirm ${NAMES[f.field]}`, onclick: () => save(f.field, "confirm") }));
  const li = el("li", {}, line);
  if (!f.review && f.status !== "ACCEPT" && !waiting(f)) li.append(el("p", { className: "why", textContent: f.reasons.map(reason).join(" ") }));
  if (answers) {
    const a = answers[f.field], same = a.truth === v;
    const text = same ? "Matches the answer key" : `Answer key: ${show(f.field, a.truth) ?? "not on the page"}`;
    li.append(el("p", { className: "key " + (same ? "good" : "bad") }, icon(same ? "ok" : "bad"), el("span", { textContent: text + (a.expected === "ACCEPT" || (same && v == null) ? "." : ". This field should go to a person.") })));
  }
  if (open) li.append(details(f));
  return li;
}

const focusField = (f) => document.querySelector(`[data-f="${f}"]`)?.focus();

function draw() {
  const d = S.doc, done = d.fields.filter((f) => f.review || f.status === "ACCEPT"), look = d.fields.filter((f) => !done.includes(f) && !waiting(f)), wait = d.fields.filter((f) => !done.includes(f) && waiting(f));
  const left = look.length + wait.length;
  $("summary").textContent = !left ? "This invoice is done" : look.length ? `${look.length} ${look.length > 1 ? "fields need" : "field needs"} a look` : `${wait.length} ${wait.length > 1 ? "values" : "value"} to confirm`;
  const alert = (...kids) => el("div", { className: "alert" }, icon("warn"), el("div", {}, ...kids));
  $("alerts").replaceChildren(
    ...(d.instructions_found.length ? [alert("This page contains text that reads like an instruction. Compare every value with the page.", el("q", { textContent: d.instructions_found.join(" ") }))] : []),
    ...(d.doc_type.is_tax_invoice === false ? [alert(`Patram says this is not a tax invoice${d.doc_type.title ? `. Its title is “${d.doc_type.title}”` : ""}.`)] : []));
  const group = (cls, ic, title, note, fs) => fs.length ? [el("section", { className: "group " + cls }, el("h3", {}, icon(ic), title), ...(note ? [el("p", { textContent: note })] : []), el("ul", {}, ...fs.map((f) => field(f, d.answers))))] : [];
  $("groups").replaceChildren(
    ...group("look", "warn", "Needs a look", "", look),
    ...group("wait", "ok", "No problem found", "These still need a person to confirm them.", wait),
    ...group("done", "ok", "Done", "", done));
  const q = d.quality, facts = { Title: d.doc_type.title ?? "None", Readable: q.patram_readable === true ? "Yes" : q.patram_readable === false ? "No" : "No answer", "Problems reported": q.patram_problems?.join(", ") || "None", "Tilt measured": `${Math.abs(q.skew_deg).toFixed(1)}°` };
  $("page-facts").replaceChildren(...Object.entries(facts).flatMap(([k, v]) => [el("dt", { textContent: k }), el("dd", { textContent: v })]));
  const items = d.line_items || [], cells = (tag, xs) => el("tr", {}, ...xs.map((x) => el(tag, { textContent: x ?? "None" }))), num = (v) => typeof v === "number" ? v.toLocaleString("en-IN", { minimumFractionDigits: 2 }) : v;
  $("items").hidden = !items.length;
  $("item-rows").replaceChildren(...items.map((r) => cells("td", [r.description, r.hsn, r.qty, num(r.rate), num(r.amount)])));
  $("export-note").textContent = left ? `${left} open ${left > 1 ? "fields" : "field"} will download without a value.` : "Every field is settled.";
}

async function store(field, action, value) {
  const id = S.id, r = await api(url("/reviews"), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ field, action, value }) });
  if (S.id !== id) return;
  S.doc.fields.find((f) => f.field === field).review = r;
  const todo = S.doc.fields.filter((f) => f.status !== "ACCEPT" && !f.review), next = todo.find((f) => !waiting(f)) || todo[0];
  S.open = next && !waiting(next) ? next.field : null;
  draw(); toast(r.warning || `${NAMES[field]} saved.`);
  if (next) focusField(next.field); else $("next").focus();
  await queue();
}
const save = guard(store);

async function queue() {
  S.docs = await api(`/api/sets/${encodeURIComponent(S.split)}/documents`);
  drawQueue();
}
function drawQueue() {
  const open = S.docs.filter((d) => d.open);
  $("queue-title").textContent = `${S.docs.length - open.length} of ${S.docs.length} done`;
  $("show-open").setAttribute("aria-pressed", !S.all); $("show-all").setAttribute("aria-pressed", S.all);
  const shown = S.docs.filter((d) => S.all || d.open || d.doc_id === S.id);
  $("queue-empty").hidden = open.length > 0 || S.all;
  $("queue").replaceChildren(...shown.map((d) => {
    const state = !d.open ? el("span", { className: "done" }, icon("ok"), "Done") : d.problems ? el("span", { className: "flag", textContent: `${d.problems} to look at` }) : el("span", { textContent: "Confirm" });
    const b = el("button", { type: "button", onclick: guard(() => openDoc(d.doc_id)) }, el("b", { textContent: d.invoice_number ?? "No number" }), el("small", { textContent: d.doc_id }), state);
    if (d.doc_id === S.id) b.setAttribute("aria-current", "true");
    return el("li", {}, b);
  }));
}

const ZOOMS = ["", "z15", "z2", "z3"];
function zoom(z) {
  const t = $("tray"), old = t.scrollWidth, cx = (t.scrollLeft + t.clientWidth / 2) / old, cy = (t.scrollTop + t.clientHeight / 2) / t.scrollHeight;
  S.zoom = Math.max(0, Math.min(ZOOMS.length - 1, z)); t.className = "tray " + (S.zoom ? `pan ${ZOOMS[S.zoom]}` : "");
  $("out").disabled = $("fit").disabled = S.zoom === 0; $("in").disabled = S.zoom === ZOOMS.length - 1;
  t.scrollTo(cx * t.scrollWidth - t.clientWidth / 2, cy * t.scrollHeight - t.clientHeight / 2);
}

async function openDoc(id) {
  S.id = id;
  const doc = await api(url());
  if ($("answers").checked) doc.answers = await api(url("/answers"));
  if (S.id !== id) return;
  S.doc = doc; S.open = doc.fields.find((f) => f.status !== "ACCEPT" && !f.review && !waiting(f))?.field ?? null;
  $("image").src = url("/image"); $("image").alt = `Invoice ${id}`; $("doc-name").textContent = id; zoom(0); $("tray").scrollTo(0, 0);
  document.querySelector(".fields").scrollTo(0, 0);
  drawQueue(); draw();
}

async function openSplit(split) {
  S.split = split; S.id = null;
  await queue();
  const first = S.docs.find((d) => d.open) || S.docs[0];
  if (!first) return notice("This set has no invoices yet.");
  await openDoc(first.doc_id); notice(""); zoom(0);
}

function arrows(box, pick) {       // up and down move between rows, as in any list
  box.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    const all = [...box.querySelectorAll(pick)], i = all.indexOf(e.target.closest(pick)); if (i < 0) return;
    e.preventDefault(); all[i + (e.key === "ArrowDown" ? 1 : -1)]?.focus();
  });
}

guard(async () => {
  $("in").onclick = () => zoom(S.zoom + 1); $("out").onclick = () => zoom(S.zoom - 1); $("fit").onclick = () => zoom(0);
  $("show-open").onclick = () => { S.all = false; drawQueue(); }; $("show-all").onclick = () => { S.all = true; drawQueue(); };
  arrows($("queue"), "button"); arrows($("groups"), ".row");
  $("next").onclick = guard(async () => {
    const i = S.docs.findIndex((d) => d.doc_id === S.id), after = [...S.docs.slice(i + 1), ...S.docs.slice(0, i)], n = after.find((d) => d.open);
    if (!n) return toast("Every invoice in this set is done.");
    await openDoc(n.doc_id); $("queue").querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
  });
  const tray = $("tray"); let drag = null;
  tray.onpointerdown = (e) => { if (S.zoom && e.pointerType === "mouse" && e.button === 0) { drag = [e.clientX + tray.scrollLeft, e.clientY + tray.scrollTop]; tray.setPointerCapture(e.pointerId); } };
  tray.onpointermove = (e) => { if (drag) tray.scrollTo(drag[0] - e.clientX, drag[1] - e.clientY); };
  tray.onpointerup = tray.onpointercancel = () => { drag = null; };
  $("image").draggable = false;
  $("answers").onchange = guard(async () => { S.doc.answers = $("answers").checked ? await api(url("/answers")) : null; draw(); });
  $("export").onclick = guard(async () => {
    const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(await api(url("/export")), null, 2)], { type: "application/json" })), download: `${S.id}.json` });
    a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  });
  const s = await api("/api/status").catch((e) => { notice("The review desk could not load. Check that the server is running, then reload."); throw e; });
  S.states = s.states; S.calibrated = s.calibrated;
  $("source").textContent = s.is_patram ? `Read by Patram 1.5 (${s.source.revision.slice(0, 8)})` : `Not Patram: these reads come from "${s.source.model}"`;
  $("source").classList.toggle("warn", !s.is_patram);
  $("split").replaceChildren(...s.splits.map((x) => el("option", { value: x, textContent: SETS[x] || x })));
  $("split").onchange = guard(() => openSplit($("split").value));
  if (!s.splits.length) return notice(s.hidden_splits.length ? "Only test sets have been read so far. They stay hidden until they have been evaluated." : "No invoices have been read yet. Run Patram on a set first, then reload this page.");
  await openSplit(s.splits[0]).catch((e) => { notice(e.message); });
})();
