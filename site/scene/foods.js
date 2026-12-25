// The five foods. Simple shapes; what makes them look good is the painted skin and how wet it is.
import { Group, MeshPhysicalMaterial, MeshStandardMaterial, InstancedMesh, Color, DoubleSide } from "../vendor/three.js";
import { TAU, add, dice, lerp, noise, outline, painted, patch, spin, spots } from "./kit.js";
import { bowlAt } from "./steel.js";

const LEVEL = 0.57;
const wet = (map, o = {}) => new MeshPhysicalMaterial({ map, roughness: 0.42, clearcoat: 0.75, clearcoatRoughness: 0.16, envMapIntensity: 0.6, ...o });

/** A leaf of coriander, or a few of them. */
const leafShape = patch({ r: 0.085, high: (x, z) => 0.012 * Math.cos(x * 30) + z * 0.12, edge: (t) => 0.62 + 0.38 * Math.abs(Math.cos(t * 1.5)) ** 0.6, rings: 4, sides: 24 });
const green = new MeshStandardMaterial({ color: "#4f8a2c", roughness: 0.6, side: DoubleSide });
function leaves(parent, list, y) { for (const [x, z, turn, size, lift = 0] of list) { const l = add(parent, leafShape, green, x, y + lift, z); l.rotation.set(0.12, turn, 0.1); l.scale.setScalar(size); } }

/** What is in a bowl: a round surface that rises and gets wider as the bowl fills. */
function filled(flat, high, material) {
  const paint = (x, w) => { flat(x, w); const g = x.createRadialGradient(w * 0.52, w * 0.54, w * 0.26, w / 2, w / 2, w * 0.46); g.addColorStop(0, "rgba(40,22,8,0)"); g.addColorStop(1, "rgba(40,22,8,.42)"); x.fillStyle = g; x.fillRect(0, 0, w, w); };
  const g = new Group(), r = bowlAt(LEVEL) + 0.012;
  add(g, patch({ r, high: (x, z, q) => high(x, z, q) + 0.016 * Math.max(0, q - 0.93) / 0.07 }), material(painted(512, 512, paint)), 0, 0, 0, false);
  return { g, level(p) { const y = lerp(0.12, LEVEL, p); g.position.y = y; const s = (bowlAt(y) + 0.012) / r; g.scale.set(s, 1, s); g.visible = p > 0.01; } };
}

export function dal() {
  const rnd = dice(3);
  const f = filled((x, w) => {
    x.fillStyle = "#cf8010"; x.fillRect(0, 0, w, w);
    spots(x, w, rnd, 500, ["#e39f26", "#b86c0a", "#d88f1a", "#e8ad3a"], [4, 30], 0.34);
    spots(x, w, rnd, 900, ["#f0c257", "#e6ad3a", "#b56a0c"], [2, 6], 0.7);                                    // the lentils
    for (const [a, b, r] of [[0.36, 0.42, 0.19], [0.62, 0.6, 0.15], [0.64, 0.3, 0.09], [0.3, 0.68, 0.08]]) {   // ghee with chilli in it
      const g = x.createRadialGradient(a * w, b * w, 0, a * w, b * w, r * w); g.addColorStop(0, "rgba(196,66,12,.72)"); g.addColorStop(0.55, "rgba(214,98,14,.5)"); g.addColorStop(1, "rgba(226,140,20,0)");
      x.fillStyle = g; x.fillRect(0, 0, w, w);
    }
    spots(x, w, rnd, 60, ["#3d2208", "#5a2f0c"], [2, 5], 0.95, 0.38);                                         // cumin
    spots(x, w, rnd, 70, ["#b52a10", "#8f1f0b"], [1.5, 4], 0.9, 0.36);
  }, (x, z) => 0.012 * noise(x * 6, z * 6, 2), (map) => wet(map, { roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.07 }));
  const chilli = add(f.g, spin(outline([[0.001, 0.29], [0.012, 0.29], [0.02, 0.2, 0.02], [0.045, 0.16, 0.05], [0.052, 0.02, 0.1], [0.03, -0.18, 0.04], [0.001, -0.27]]), 14),
    new MeshPhysicalMaterial({ color: "#8e1a10", roughness: 0.3, clearcoat: 0.8, clearcoatRoughness: 0.2, side: DoubleSide }), -0.12, 0.05, 0.08);
  chilli.rotation.set(Math.PI / 2, 0, 0.9);
  leaves(f.g, [[0.26, -0.22, 0.4, 1.25], [0.33, -0.12, 2.3, 1], [0.2, 0.3, 1.2, 1.1], [-0.38, -0.28, 4, 0.9]], 0.028);
  return f;
}

export function palak() {
  const rnd = dice(8), lump = (x, z) => 0.03 * noise(x * 5, z * 5, 6) + 0.018 * noise(x * 11, z * 11, 9);
  const f = filled((x, w) => {
    x.fillStyle = "#3f6a22"; x.fillRect(0, 0, w, w);
    spots(x, w, rnd, 700, ["#2f5518", "#54822c", "#4a7728", "#36601c"], [4, 26], 0.42);
    spots(x, w, rnd, 420, ["#6b9a3a", "#254710"], [1.5, 5], 0.6);
    x.strokeStyle = "rgba(250,244,226,.9)"; x.lineCap = "round";                                                // cream, poured in a turn
    for (let i = 0; i < 90; i++) { const t = i / 90, a = t * TAU * 1.35 + 0.4, r = (0.13 + t * 0.2) * w; x.lineWidth = 9 * Math.sin(t * Math.PI) + 1.5; x.beginPath(); x.moveTo(w / 2 + Math.cos(a) * r, w / 2 + Math.sin(a) * r); x.lineTo(w / 2 + Math.cos(a + 0.12) * (r + 1.4), w / 2 + Math.sin(a + 0.12) * (r + 1.4)); x.stroke(); }
  }, lump, (map) => wet(map, { roughness: 0.45, clearcoat: 0.6, clearcoatRoughness: 0.22 }));
  const skin = new MeshPhysicalMaterial({ roughness: 0.55, clearcoat: 0.25, clearcoatRoughness: 0.4, map: painted(128, 128, (x, w) => {
    x.fillStyle = "#f6e9cb"; x.fillRect(0, 0, w, w); spots(x, w, rnd, 90, ["#fff7e4", "#edd9ae"], [4, 18], 0.5, 0.72); spots(x, w, rnd, 26, ["#c98f45", "#b97a33", "#dcae68"], [4, 14], 0.42, 0.7);
  }) });
  const cube = soft(0.155, 5);
  for (const [x, z, y, turn, tip] of [[-0.24, 0.2, 0.06, 0.3, 0.1], [0.12, 0.3, 0.075, 1.0, -0.14], [0.34, -0.02, 0.055, 0.55, 0.12], [-0.02, -0.03, 0.1, 0.1, 0.1], [-0.4, -0.12, 0.05, 1.2, -0.08], [0.1, -0.36, 0.06, 0.75, 0.1]]) {
    const c = add(f.g, cube, skin, x, y, z); c.rotation.set(tip, turn, tip * 0.7);
  }
  return f;
}

/** A cube whose corners were rounded by hand. */
function soft(half, power) {
  const g = spin(Array.from({ length: 25 }, (_, i) => { const t = (i / 24) * Math.PI; return [Math.max(0.0001, Math.sin(t)), Math.cos(t)]; }), 48), p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i), k = half / (Math.abs(x) ** power + Math.abs(y) ** power + Math.abs(z) ** power) ** (1 / power);
    p.setXYZ(i, x * k, y * k * 0.86, z * k); uv.setXY(i, 0.5 + (x * k) / (half * 2.2) + y * 0.1, 0.5 + (z * k) / (half * 2.2) + y * 0.1);
  }
  g.computeVertexNormals();
  return g;
}

export function curd() {
  const rnd = dice(5);
  const f = filled((x, w) => {
    x.fillStyle = "#f3eddf"; x.fillRect(0, 0, w, w);
    spots(x, w, rnd, 160, ["#f8f1e2", "#e3d8c0"], [10, 50], 0.35);
    for (let i = 0; i < 420; i++) { const a = rnd() * TAU, d = (rnd() + rnd()) * 0.085 * w; x.globalAlpha = 0.85; x.fillStyle = ["#6b4320", "#8a5a2c", "#b2361a"][i % 3]; x.beginPath(); x.arc(w * 0.53 + Math.cos(a) * d * 1.5, w * 0.47 + Math.sin(a) * d, 0.8 + rnd() * 1.7, 0, TAU); x.fill(); }
    x.globalAlpha = 1;
  }, (x, z, q) => { const a = Math.atan2(x, z), r = Math.hypot(x, z); return 0.046 * Math.sin(r * 17 - a) * Math.min(1, r * 4) * (1 - q ** 6) + 0.03 * (1 - q * q); },   // stirred once with a spoon
    (map) => wet(map, { roughness: 0.38, clearcoat: 0.6, clearcoatRoughness: 0.2, envMapIntensity: 0.55 }));
  return f;
}

export const ROTI = { r: 1.2, thick: 0.05 };
/** One roti. No two are alike, so each gets its own seed. */
export function roti(seed) {
  const rnd = dice(20 + seed), edge = (t) => 0.97 + 0.03 * noise(Math.cos(t) * 1.7 + seed * 9, Math.sin(t) * 1.7, 3) + 0.008 * noise(Math.cos(t) * 7, Math.sin(t) * 7 + seed, 5);
  const puff = (x, z, q) => ROTI.thick + 0.034 * noise(x * 1.9 + seed * 5, z * 1.9, 7) + 0.014 * noise(x * 5.5, z * 5.5 + seed, 8) - 0.03 * q ** 5;
  const map = painted(768, 768, (x, w) => {
    x.fillStyle = "#d3b07c"; x.fillRect(0, 0, w, w);
    spots(x, w, rnd, 420, ["#e6cda0", "#c39a60", "#dcbd8b", "#b98d52"], [10, 58], 0.28);
    spots(x, w, rnd, 900, ["#f3e4c4", "#b48a52"], [1, 5], 0.42);
    for (let i = 0; i < 58; i++) {                                    // where it touched the hot pan
      const a = rnd() * TAU, d = Math.sqrt(rnd()) * 0.38 * w, cx = w / 2 + Math.cos(a) * d, cy = w / 2 + Math.sin(a) * d, size = 6 + rnd() ** 2.4 * 50;
      for (let k = 0; k < 16; k++) { x.globalAlpha = 0.2; x.fillStyle = k < 9 ? "#94612f" : "#4d2c14"; const s = size * (k < 9 ? 1 : 0.55); x.beginPath(); x.ellipse(cx + (rnd() - 0.5) * s, cy + (rnd() - 0.5) * s, s * (0.3 + rnd() * 0.5), s * (0.25 + rnd() * 0.4), rnd() * 3, 0, TAU); x.fill(); }
    }
    x.globalAlpha = 1;
    const g = x.createRadialGradient(w / 2, w / 2, w * 0.36, w / 2, w / 2, w * 0.46); g.addColorStop(0, "rgba(168,120,66,0)"); g.addColorStop(1, "rgba(168,120,66,.42)"); x.fillStyle = g; x.fillRect(0, 0, w, w);
  });
  const g = new Group();
  add(g, patch({ r: ROTI.r, high: puff, edge, thick: ROTI.thick + 0.03, rings: 40, sides: 120 }), new MeshStandardMaterial({ map, bumpMap: map, bumpScale: 3.2, roughness: 0.82, envMapIntensity: 0.5, side: DoubleSide }));
  return g;
}

export const RICE = { r: 0.88, h: 0.66 };
/** A katori of rice, turned out onto the plate. */
export function rice(count) {
  const rnd = dice(12), g = new Group(), { r, h } = RICE, line = outline([[r, 0], [r - 0.03, 0.12, 0.05], [r - 0.16, h - 0.08, 0.16], [0.4, h, 0.2], [0.001, h]].reverse(), 8);
  add(g, spin(line.map(([x, y]) => [x * 0.95, y * 0.95]), 48), new MeshStandardMaterial({ color: "#d9cfb8", roughness: 0.9 }));
  const grain = spin([[0.0001, 0.5], [0.13, 0.42], [0.2, 0.18], [0.21, -0.12], [0.15, -0.4], [0.0001, -0.5]], 7), many = new InstancedMesh(grain, new MeshStandardMaterial({ roughness: 0.42, envMapIntensity: 0.65 }), count);
  const len = [0]; for (let i = 1; i < line.length; i++) len.push(len[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]) * (line[i][0] + line[i - 1][0]));
  const o = new Group(), tint = new Color();
  for (let i = 0; i < count; i++) {
    const loose = i > count * 0.965, a = rnd() * TAU, want = rnd() * len[len.length - 1]; let k = len.findIndex((v) => v >= want); k = Math.max(1, k);
    const t = (want - len[k - 1]) / (len[k] - len[k - 1] || 1), x = lerp(line[k - 1][0], line[k][0], t), y = lerp(line[k - 1][1], line[k][1], t), d = loose ? r + 0.02 + rnd() ** 2 * 0.22 : x;
    o.position.set(Math.sin(a) * d, loose ? 0.02 : y + (rnd() - 0.35) * 0.03, Math.cos(a) * d);
    const nx = line[k][1] - line[k - 1][1], steep = Math.atan2(Math.abs(nx), Math.abs(line[k][0] - line[k - 1][0]) + 1e-6);
    o.rotation.set(0, a, 0); o.rotateX(loose ? 0 : steep); o.rotateY(rnd() * TAU); o.rotateX(Math.PI / 2 + (rnd() - 0.5) * 0.7);
    const s = 0.15 + rnd() * 0.055; o.scale.set(s * 0.92, s, s * 0.92); o.updateMatrix(); many.setMatrixAt(i, o.matrix);
    many.setColorAt(i, tint.set(rnd() > 0.985 ? "#5b3a16" : "#f5efdf").multiplyScalar(0.84 + rnd() * 0.16));
  }
  many.castShadow = true; many.receiveShadow = true; g.add(many);
  return g;
}
