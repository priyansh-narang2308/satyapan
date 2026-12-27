const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const NAMES = { B1: "Trust one Patram answer", B3: "Accept when two answers agree", S_no_checks: "Satyapan without its checks", S: "Satyapan" };
const COLS = 100, CELL = 12;       // one square per value, drawn on a canvas because there are thousands

const site = await (await fetch("/static/site/landing.json")).json();

import("/static/scene.js").then(({ start }) => start(document.getElementById("scene"), document.getElementById("story"), site.sample)).catch((e) => {
  console.warn("3D view unavailable, showing the invoice image instead.", e);
  const still = document.querySelector(".still"), img = still.querySelector("img");
  still.querySelectorAll("source").forEach((x) => x.remove()); img.src = "/static/site/invoice.webp";
  document.documentElement.classList.add("flat");
});

const test = site.sets.certify2, num = (n) => n.toLocaleString("en-IN");
for (const [k, name] of Object.entries(NAMES)) {
  const s = test.systems[k], c = el("canvas", { className: "cells", width: COLS * CELL, height: Math.ceil(test.values / COLS) * CELL }), g = c.getContext("2d");
  c.setAttribute("aria-hidden", "true");
  for (let i = 0; i < test.values; i++) {
    g.fillStyle = i < s.unsafe ? "#c02a1c" : i < s.accepted ? (k === "S" ? "#1d6a4a" : "#a8cdb7") : "#e6efe9";
    g.fillRect((i % COLS) * CELL, Math.floor(i / COLS) * CELL, CELL - 3, CELL - 3);
  }
  const text = el("p", {}, `${num(s.accepted)} accepted, `, el("b", { textContent: `${num(s.unsafe)} unsafe` }));
  document.getElementById("plots").append(el("div", { className: "plot" + (k === "S" ? " ours" : "") },
    el("div", {}, el("h3", { textContent: name }), text), c));
}

fetch("/api/status").then((r) => r.json()).then((s) => {
  if (s.calibrated) return;        // a copy without the passed certification accepts nothing, and says so
  document.getElementById("state").textContent = "Nothing is accepted automatically yet";
  document.getElementById("state-text").textContent = "This copy has no passed certification for its rules, so a person confirms every value.";
}).catch(() => {});
