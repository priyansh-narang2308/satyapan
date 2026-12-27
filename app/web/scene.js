// The landing scene: one development invoice and Patram's stored reads of it, as the coloured copies of an invoice book.
// Build: app/web/build.sh. Units: 100 image pixels = 1. Only position, camera and paper are drawn here; every
// value on a copy comes from landing.json, which scripts/build_site_data.py computes from the stored evidence.
import { CanvasTexture, DirectionalLight, DoubleSide, Group, HemisphereLight, Mesh, MeshBasicMaterial, MeshStandardMaterial,
  MultiplyBlending, PCFShadowMap, PerspectiveCamera, PlaneGeometry, Scene, ShadowMaterial, SRGBColorSpace, Vector3, WebGLRenderer } from "three";

const W = 1270, H = 872, K = 2;                       // image size, texture scale
const at = (x, y, z = 0) => new Vector3((x - W / 2) / 100, (H / 2 - y) / 100, z);
const INK = "#1b2140", RED = "#c02a1c";
// [left, right, baseline, align] of each printed value, in image pixels
const PLACE = { supplier_gstin: [150, 386, 178], buyer_gstin: [201, 431, 280], invoice_number: [857, 1001, 122], invoice_date: [871, 1000, 150],
  place_of_supply: [911, 1022, 179], taxable_value: [1101, 1214, 438, 1], total_tax: [1103, 1214, 563, 1], total_amount: [1079, 1214, 646, 1] };
const COPIES = [["kv_schema", "#f9c3cf", "Whole invoice"], ["ocr3_targeted", "#fae08a", "Each field alone"], ["ocr3_crop", "#b9d8f5", "Enlarged"]];

const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
const clamp = (t) => Math.min(1, Math.max(0, t));

function canvas(w, h) { const c = document.createElement("canvas"); c.width = w; c.height = h; return [c, c.getContext("2d")]; }
function texture(c, aniso) { const t = new CanvasTexture(c); t.colorSpace = SRGBColorSpace; t.anisotropy = aniso; return t; }

function copySheet(img, colour, reads, op, truth) {
  const [c, g] = canvas(W * K, H * K);
  g.scale(K, K);
  g.fillStyle = colour; g.fillRect(0, 0, W, H);
  g.globalAlpha = 0.2; g.globalCompositeOperation = "multiply"; g.drawImage(img, 0, 0, W, H);   // the form, faint
  g.globalAlpha = 1; g.globalCompositeOperation = "source-over";
  for (const [f, [l, r, base, right]] of Object.entries(PLACE)) {
    const text = reads[f][op];
    g.fillStyle = colour; g.fillRect(l - 4, base - 22, r - l + 8, 29);
    if (!text) continue;
    g.font = "600 28px Reads"; const w = g.measureText(text).width, x = right ? r - w : l;
    g.fillStyle = colour; g.fillRect(x - 6, base - 24, w + 12, 32);
    const off = f === "buyer_gstin" && text !== truth;
    if (off) { g.fillStyle = RED; g.fillRect(x - 8, base - 26, w + 16, 35); }
    g.fillStyle = off ? "#fff" : INK; g.fillText(text, x, base);
  }
  return c;
}

function strip(w, h, colour, label, text, marks = []) {     // a slip of paper with one value; marks = red characters
  const [c, g] = canvas(w * 100 * K, h * 100 * K), size = h * 100 * K * 0.46;
  g.fillStyle = colour; g.fillRect(0, 0, c.width, c.height);
  g.textBaseline = "middle"; g.fillStyle = INK; g.font = `540 ${size * 0.74}px Anek`; g.fillText(label, size * 0.6, c.height * 0.54);
  g.font = `600 ${size}px Reads`;
  const cw = g.measureText("0").width, x0 = c.width - size * 0.6 - cw * [...text].length;
  [...text].forEach((ch, i) => {
    if (marks.includes(i)) { g.fillStyle = RED; g.fillRect(x0 + i * cw - cw * 0.12, c.height * 0.17, cw * 1.24, c.height * 0.66); }
    g.fillStyle = marks.includes(i) ? "#fff" : INK; g.fillText(ch, x0 + i * cw, c.height * 0.52);
  });
  return c;
}

export async function start(canvasEl, story, sample) {
  const img = new Image(); img.src = "/static/site/invoice.webp";
  await Promise.all([img.decode(), document.fonts.load("600 28px Reads", "0O₹"), document.fonts.load("540 28px Anek", "W")]);
  const renderer = new WebGLRenderer({ canvas: canvasEl, antialias: true, alpha: true });
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = PCFShadowMap;
  const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const scene = new Scene(), camera = new PerspectiveCamera(28, 1, 0.5, 120);
  scene.add(new HemisphereLight("#ffffff", "#dcefe3", 2.35));
  const sun = new DirectionalLight("#fffaf0", 1.55); sun.position.set(-9, 12, 22); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 9; sun.shadow.intensity = 0.55; sun.shadow.bias = -0.0006; sun.shadow.normalBias = 0.03;
  Object.assign(sun.shadow.camera, { left: -17, right: 17, top: 15, bottom: -15, near: 1, far: 60 }); scene.add(sun);
  const floor = new Mesh(new PlaneGeometry(90, 90), new ShadowMaterial({ color: "#0c3324", opacity: 0.4 }));
  floor.position.z = -0.35; floor.receiveShadow = true; scene.add(floor);

  const paper = (c, w = W / 100, h = H / 100, seg = [36, 26]) => {
    const m = new Mesh(new PlaneGeometry(w, h, ...seg), new MeshStandardMaterial({ map: texture(c, aniso), roughness: 0.94, side: DoubleSide }));
    m.castShadow = m.receiveShadow = true; return m;
  };
  const [oc, og] = canvas(W * K, H * K); og.imageSmoothingQuality = "high"; og.drawImage(img, 0, 0, W * K, H * K);
  const truth = sample.suggested.buyer_gstin;
  const sheets = [paper(oc), ...COPIES.map(([op, colour]) => paper(copySheet(img, colour, sample.reads, op, truth)))];
  scene.add(...sheets);
  const bend = (m, amount, phase) => {                   // paper lifts at two corners
    if (m.userData.bend === amount) return; m.userData.bend = amount;
    const p = m.geometry.attributes.position; m.userData.flat ??= p.array.slice(); const f = m.userData.flat;
    for (let i = 0; i < p.count; i++) {
      const u = f[i * 3] / 6.35, v = f[i * 3 + 1] / 4.36, d = Math.max(0, u * 0.72 + v * 0.7 - 0.35), e = Math.max(0, -u * 0.7 - v * 0.72 - 0.4);
      p.array[i * 3 + 2] = amount * (d * d * 2.1 + e * e * 1.5 + 0.12 * Math.sin(u * 2.4 + phase) * Math.cos(v * 1.7));
    }
    p.needsUpdate = true; m.geometry.computeVertexNormals();
  };

  // slips for step 2 (the GSTIN) and step 3 (the two amounts)
  const g2 = new Group(), g3 = new Group(); scene.add(g2, g3);
  const slip = (c, w, h, x, y, group) => { const m = paper(c, w, h, [1, 1]); m.userData.home = at(x, y, 0.34).add(new Vector3(w / 2, -h / 2, 0)); group.add(m); return m; };
  COPIES.forEach(([op, colour, label], i) => {
    const t = sample.reads.buyer_gstin[op], marks = [...t].map((ch, k) => (ch !== truth[k] ? k : -1)).filter((k) => k >= 0);
    slip(strip(6.3, 0.66, colour, label, t, marks), 6.3, 0.66, 46, 312 + i * 80, g2);
  });
  const inr = (v) => "₹" + Number(v).toLocaleString("en-IN");
  slip(strip(4.3, 0.66, "#fae08a", "In figures", inr(sample.suggested.total_amount)), 4.3, 0.66, 794, 676, g3);
  slip(strip(4.3, 0.66, "#fae08a", "In words", inr(sample.words_amount)), 4.3, 0.66, 222, 706, g3);
  const glow = (l, t, r, b) => {                         // highlighter on the original
    const m = new Mesh(new PlaneGeometry((r - l) / 100, (b - t) / 100), new MeshBasicMaterial({ color: "#ffe25c", transparent: true, opacity: 1, blending: MultiplyBlending, premultipliedAlpha: true, depthWrite: false }));
    m.position.copy(at((l + r) / 2, (t + b) / 2, 0.02)); m.renderOrder = 2; scene.add(m); return m;
  };
  const hi2 = glow(196, 257, 437, 287), hi3 = [glow(1072, 622, 1220, 654), glow(212, 672, 660, 698)];

  // Key poses. Sheets: [x, y, z, tilt]. Camera: position, look-at, and the width of the world that must fit beside the text.
  const POSES = [
    { cam: [-8.5, -15, 21], look: [0.3, 0.4, 2.2], fit: 15.5, bend: 1, s: [[0, 0, 0, 0], [0.5, 0.35, 2.1, 0.03], [1.0, 0.7, 4.2, -0.02], [1.5, 1.05, 6.3, 0.035]], a: 0, b: 0 },
    { cam: [0, -4.5, 30], look: [0, 0, 0], fit: 26.5, bend: 0.32, s: [[-6.6, 4.65, 0, 0.012], [6.6, 4.65, 0, -0.012], [-6.6, -4.65, 0, -0.01], [6.6, -4.65, 0, 0.014]], a: 0, b: 0 },
    { cam: [-3.1, -2.6, 13], look: [-2.75, 0.75, 0], fit: 7.4, bend: 0, s: [[0, 0, 0, 0], [16, 5, 1, 0.3], [17, -3, 1.5, -0.2], [16, -11, 2, 0.25]], a: 1, b: 0 },
    { cam: [0, -4.2, 19], look: [0, -0.1, 0], fit: 13.2, bend: 0, s: [[0, 0, 0, 0], [22, 8, 1, 0.3], [23, -3, 1.5, -0.2], [22, -14, 2, 0.25]], a: 0, b: 1 }];

  const look = new Vector3(), pos = new Vector3(), v = new Vector3(), mouse = { x: 0, y: 0 };
  const still = matchMedia("(prefers-reduced-motion: reduce)"), steps = [...story.querySelectorAll(".step")];
  let target = 0, now = -1, mx = 0, my = 0, vw = 0, vh = 0, raf = 0, last = 0, narrow = false;

  function progress() {                                  // which text block is at the middle of the screen, as 0..3
    const mid = innerHeight * (narrow ? 0.4 : 0.5), c = steps.map((s, i) => { const r = s.getBoundingClientRect(); return i === 0 ? r.top + innerHeight / 2 : i === steps.length - 1 ? r.bottom - innerHeight / 2 : (r.top + r.bottom) / 2; });
    for (let i = steps.length - 1; i >= 0; i--) if (c[i] <= mid) return i === steps.length - 1 ? i : i + clamp((mid - c[i]) / (c[i + 1] - c[i]));
    return 0;
  }
  function pose(p) {
    const i = Math.min(POSES.length - 2, Math.floor(p)), t = still.matches ? Math.round(p - i) : ease(clamp((p - i - 0.18) / 0.64)), A = POSES[i], B = POSES[i + 1];
    sheets.forEach((m, k) => {
      const a = A.s[k], b = B.s[k];
      m.position.set(lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t) + 0.02 * k + Math.sin(Math.PI * t) * 0.5 * k); m.rotation.z = lerp(a[3], b[3], t);
      m.visible = k === 0 || Math.abs(m.position.x) < 15.5;
      bend(m, Math.round(lerp(A.bend, B.bend, t) * 60) / 60, k * 1.7);
    });
    const show = (g, amt, from) => { g.visible = amt > 0.01; g.children.forEach((m, k) => { const q = ease(clamp(amt * 1.5 - k * 0.22)); m.position.copy(m.userData.home).add(v.set((1 - q) * from, 0, (1 - q) * 1.6)); m.rotation.y = (1 - q) * 0.5; m.scale.setScalar(Math.max(0.001, q)); }); };
    const sa = clamp((lerp(A.a, B.a, t) - 0.45) / 0.55), sb = clamp((lerp(A.b, B.b, t) - 0.45) / 0.55);
    show(g2, sa, 3); show(g3, sb, 1.5);
    const mark = (m, q) => { m.visible = q > 0.01; m.material.color.set("#ffffff").lerp(v3Yellow, q); };
    mark(hi2, sa); hi3.forEach((m) => mark(m, sb));

    look.fromArray(A.look).lerp(v.fromArray(B.look), t); pos.fromArray(A.cam).lerp(v.fromArray(B.cam), t).sub(look).normalize();
    const free = narrow ? 1 : 0.6, fit = lerp(A.fit, B.fit, t), half = Math.tan((camera.fov * Math.PI) / 360);
    const byWidth = fit / (2 * half * (vw / vh) * free), byHeight = (fit * 0.71) / (2 * half * (narrow ? 0.5 : 0.92));
    pos.applyAxisAngle(v.set(0, 0, 1), mx * 0.07).multiplyScalar(Math.max(byWidth, byHeight)); pos.y += my * 0.6;
    camera.position.copy(look).add(pos); camera.up.set(0, 1, 0); camera.lookAt(look);
    // keep the subject beside the text (desktop) or above it (phone; below it in the opening)
    const first = clamp(1 - p * 1.6);
    if (narrow) camera.setViewOffset(vw, vh, 0, vh * lerp(0.2, -0.43, first), vw, vh); else camera.setViewOffset(vw, vh, -vw * lerp(0.19, 0.17, first), 0, vw, vh);
  }
  const v3Yellow = new MeshBasicMaterial({ color: "#ffe25c" }).color;

  function size() {
    const w = canvasEl.parentElement.clientWidth, h = canvasEl.parentElement.clientHeight; if (w === vw && h === vh) return;
    vw = w; vh = h; narrow = w <= 820; renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); renderer.setSize(w, h, false); camera.aspect = w / h; now = -1;
  }
  function frame(time) {                                 // draws only while something is moving
    raf = 0; const dt = Math.min(0.05, (time - last) / 1000 || 0.016); last = time;
    size(); target = progress();
    const k = still.matches ? 1 : 1 - Math.exp(-dt * 9);
    now = now < 0 ? target : lerp(now, target, k); mx = lerp(mx, mouse.x, k * 0.5); my = lerp(my, mouse.y, k * 0.5);
    pose(now); renderer.render(scene, camera);
    if (Math.abs(now - target) > 0.0005 || Math.abs(mx - mouse.x) + Math.abs(my - mouse.y) > 0.002) ask();
  }
  const ask = () => { if (!raf) raf = requestAnimationFrame(frame); };
  addEventListener("scroll", () => { if (story.getBoundingClientRect().bottom > -50) ask(); }, { passive: true });
  addEventListener("resize", ask); still.addEventListener("change", ask);
  if (matchMedia("(pointer: fine)").matches) addEventListener("pointermove", (e) => {
    if (still.matches || scrollY > story.offsetHeight) return; mouse.x = e.clientX / innerWidth - 0.5; mouse.y = 0.5 - e.clientY / innerHeight; ask(); }, { passive: true });
  document.documentElement.classList.add("live"); size(); frame(performance.now());
}
