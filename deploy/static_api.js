"use strict";
// The online review desk has no server. This file answers the calls that app/server.py answers locally: reads come from
// files written by deploy/space.py, and a visitor's edits stay in that visitor's browser.
// tests/test_static_site.py sends the same requests to both and compares the answers.
(() => {
  const real = window.fetch.bind(window), KEY = "satyapan-reviews";
  let memory = {};
  const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return memory; } };
  const save = (all) => { memory = all; try { localStorage.setItem(KEY, JSON.stringify(all)); } catch { /* storage is off: edits last until the page is closed */ } };
  const reply = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  const fail = (status, detail) => reply({ detail }, status);
  const file = async (path) => { const r = await real(path); if (!r.ok) throw r; return r.json(); };
  let status;
  const getStatus = () => (status ??= file("/data/status.json").catch((e) => { status = null; throw e; }));

  // --- the same parsing as satyapan.decide.evidence.normalise, for the eight fields ---
  const NULLS = new Set(["", "null", "none", "n/a", "na", "nil", "-", "not available", "not mentioned", "not found"]);
  const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
  const digits = (s) => s.replace(/[०-९]/g, (c) => String(c.charCodeAt(0) - 0x966));
  function amount(s) {
    let t = s.trim().toLowerCase();
    const zeros = /\b(lakh|lac)s?\b/.test(t) ? 5 : /\bcrores?\b/.test(t) ? 7 : 0;
    t = t.replace(/(₹|rs\.?|inr|\/-|\(|\)|lakhs?|lacs?|crores?)/g, "").replace(/[, ]/g, "");
    const m = /\d+(\.\d+)?/.exec(t);
    if (!m) return null;
    const [whole, part = ""] = m[0].split("."), all = whole + part.padEnd(zeros + 3, "0"), cut = whole.length + zeros + 2;
    const paise = BigInt(all.slice(0, cut)) + (all[cut] >= "5" ? 1n : 0n), p = paise.toString().padStart(3, "0");
    return `${t.startsWith("-") ? "-" : ""}${p.slice(0, -2)}.${p.slice(-2)}`;
  }
  function day(y, m, d) {
    const t = new Date(0); t.setUTCFullYear(y, m - 1, d);
    if (y < 1 || t.getUTCFullYear() !== y || t.getUTCMonth() !== m - 1 || t.getUTCDate() !== d) return null;
    return `${String(y).padStart(4, "0")}-${String(m).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  }
  function date(s) {
    s = s.trim();
    const month = (x) => MONTHS.indexOf(x.toLowerCase()) + 1, year = (y) => +y < 100 ? +y + 2000 : +y;
    let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s); if (m) return day(+m[1], +m[2], +m[3]);
    m = /^(\d{1,2})[-/. ](\d{1,2})[-/. ](\d{2,4})$/.exec(s); if (m) return day(year(m[3]), +m[2], +m[1]);
    m = /^(\d{1,2})[-/ ]?([A-Za-z]{3})[A-Za-z]*[-/,. ]+(\d{2,4})$/.exec(s); if (m) return day(year(m[3]), month(m[2]), +m[1]);
    m = /^([A-Za-z]{3})[A-Za-z]*\.? (\d{1,2}),? (\d{4})$/.exec(s); if (m) return day(+m[3], month(m[1]), +m[2]);
    return null;
  }
  function state(text, codes, current) {
    const m = /(?<!\d)(\d{2})(?!\d)/.exec(text.trim());
    if (m && codes[m[1]]) return m[1];
    const t = text.trim().replace(/\(\s*[A-Za-z]{2}\s*\)/g, " ").toLowerCase().replace(/[^a-z ]/g, " ").replace(/\s+/g, " ").trim();
    if (!t) return null;
    const hit = current.find(([, n]) => n.toLowerCase() === t) || (t.length > 4 && current.find(([, n]) => n.toLowerCase().startsWith(t)));
    return hit ? hit[0] : null;
  }
  function normalise(field, value, s) {
    if (value == null || NULLS.has(String(value).trim().replace(/^"+|"+$/g, "").toLowerCase())) return null;
    const v = digits(String(value));
    if (["taxable_value", "total_tax", "total_amount"].includes(field)) return amount(v);
    if (field.endsWith("gstin")) return v.replace(/[\s\-.:/]/g, "").toUpperCase() || null;
    if (field === "invoice_date") return date(v);
    if (field === "place_of_supply") return state(v, s.states, s.current_states);
    return v.replace(/\s+/g, "").toUpperCase() || null;
  }
  function checkDigit(g) {
    const A = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";
    const sum = [...g.slice(0, 14)].reduce((t, c, i) => { const v = A.indexOf(c) * (i % 2 ? 2 : 1); return t + Math.floor(v / 36) + v % 36; }, 0);
    return A[(36 - sum % 36) % 36] === g[14];
  }

  // --- the calls ---
  const FIELDS = ["supplier_gstin", "buyer_gstin", "invoice_number", "invoice_date", "place_of_supply", "taxable_value", "total_tax", "total_amount"];
  async function answer(path, opt) {
    const s = await getStatus();
    if (path === "/api/status") { const { current_states, ...out } = s; return reply(out); }
    const m = /^\/api\/sets\/([^/]+)\/documents(?:\/([^/]+)(?:\/(\w+))?)?$/.exec(path);
    if (!m) return fail(404, "Not Found");
    const [split, id, tail] = [decodeURIComponent(m[1]), m[2] && decodeURIComponent(m[2]), m[3]];
    if (!s.splits.includes(split)) return fail(404, "There is no evidence for this set.");
    const all = load(), mine = (all[split] ??= {}), list = await file(`/data/${split}/index.json`);
    if (!id) return reply(list.map(({ fields, ...d }) => {
      const left = Object.entries(fields).filter(([f]) => !mine[`${d.doc_id} ${f}`]), n = mine[`${d.doc_id} invoice_number`];
      return { ...d, open: left.length, problems: left.filter(([, bad]) => bad).length, invoice_number: n ? n.value : d.invoice_number };
    }));
    if (!list.some((d) => d.doc_id === id)) return fail(404, "There is no evidence for this document.");
    if (tail === "answers") return reply(await file(`/data/${split}/${id}.answers.json`));
    const doc = await file(`/data/${split}/${id}.json`);
    if (!tail) return reply({ ...doc, fields: doc.fields.map((f) => ({ ...f, review: mine[`${id} ${f.field}`] ?? null })) });
    if (tail === "export") {
      const open = doc.fields.filter((f) => f.status !== "ACCEPT" && !mine[`${id} ${f.field}`]).length;
      return reply({ doc_id: id, image_sha256: doc.sha256, source: s.source, complete: open === 0, fields: Object.fromEntries(doc.fields.map((f) => {
        const r = mine[`${id} ${f.field}`];
        return [f.field, r ? { value: r.value, decided_by: "person", action: r.action }
          : f.status === "ACCEPT" ? { value: f.candidate, decided_by: "satyapan", risk: f.risk }
            : { value: null, decided_by: null, status: f.status, suggestion: f.candidate, reasons: f.reasons }];
      })) });
    }
    if (tail !== "reviews" || opt?.method !== "POST") return fail(404, "Not Found");
    const { field, action, value: typed = null } = JSON.parse(opt.body);
    if (!["confirm", "correct", "not_on_document"].includes(action) || String(typed ?? "").length > 200) return fail(422, "The value is too long.");
    if (!FIELDS.includes(field)) return fail(422, "Unknown field.");
    const f = doc.fields.find((x) => x.field === field);
    let value = null, warning = null;
    if (action === "confirm") {
      value = f.candidate;
      if (value == null) return fail(422, "There is no value to confirm.");
    } else if (action === "correct") {
      value = normalise(field, typed, s);
      if (value == null) return fail(422, "That value could not be read as this kind of field.");
      if (field.endsWith("gstin") && !/^[A-Z0-9]{15}$/.test(value)) return fail(422, "A GSTIN has 15 letters and digits.");
      if (field.endsWith("gstin") && !checkDigit(value)) warning = "Saved, but the check digit of this GSTIN is wrong. Compare it with the page once more.";
    }
    const row = { doc_id: id, field, action, value, warning, system_value: f.candidate, system_status: f.status, image_sha256: doc.sha256, at: new Date().toISOString().replace(/\.\d+Z$/, "+00:00") };
    mine[`${id} ${field}`] = row; save(all);
    return reply(row);
  }
  window.fetch = async (path, opt) => {
    if (typeof path !== "string" || !path.startsWith("/api/")) return real(path, opt);
    try { return await answer(path, opt); } catch (e) { return fail(503, "The file could not be loaded. Check your connection and try again."); }
  };
})();
