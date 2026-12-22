const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const NAMES = { B0: "Raw Patram", B1: "Patram, keeping its own “I don’t know”", B3: "Accept when two reads agree", S: "Satyapan’s checks" };

const pilot = await (await fetch("/static/site/pilot.json")).json();
for (const [k, name] of Object.entries(NAMES)) {
  const s = pilot.systems[k], cells = el("div", { className: "cells" });
  cells.setAttribute("aria-hidden", "true");
  for (let i = 0; i < pilot.fields; i++) cells.append(el("i", { className: i < s.unsafe ? "bad" : i < s.through ? "" : "off" }));
  const text = el("p", {}, `${s.through} let through, `, el("b", { textContent: `${s.unsafe} unsafe` }));
  document.getElementById("plots").append(el("div", { className: "plot" + (k === "S" ? " ours" : "") },
    el("div", {}, el("h3", { textContent: name }), text), cells));
}

fetch("/api/status").then((r) => r.json()).then((s) => {
  if (!s.calibrated) return;
  document.getElementById("state").textContent = "See what it accepts, and why";
  document.getElementById("state-text").textContent = "Every accepted value comes with the reads and checks behind it. Everything else waits for a person.";
}).catch(() => {});

try {
  const { start } = await import("/static/scene.js");
  await start(document.getElementById("scene"), document.getElementById("story"), pilot.sample);
  document.documentElement.classList.add("live");
} catch (e) { console.warn("3D view unavailable, showing the invoice image instead.", e); }
