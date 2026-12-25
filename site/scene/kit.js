// Shapes, textures and small sums that every part of the scene uses.
import { BufferGeometry, BufferAttribute, CanvasTexture, SRGBColorSpace, Mesh } from "../vendor/three.js";

export const TAU = Math.PI * 2;
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const ramp = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const damp = (a, b, rate, dt) => lerp(a, b, 1 - Math.exp(-rate * dt));

/** The same "random" numbers on every visit, so that the food always looks the way it was looked at. */
export function dice(seed) { let s = seed * 7919 + 1; return () => (s = (s * 16807) % 2147483647) / 2147483647; }

/** Soft noise between -1 and 1. */
export function noise(x, y, seed = 0) {
  const at = (i, j) => { const n = Math.sin(i * 127.1 + j * 311.7 + seed * 74.7) * 43758.5453; return (n - Math.floor(n)) * 2 - 1; };
  const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v);
  return lerp(lerp(at(i, j), at(i + 1, j), a), lerp(at(i, j + 1), at(i + 1, j + 1), a), b);
}

/** A corner list [radius, height, how round] becomes a smooth outline. */
export function outline(corners, steps = 6) {
  const out = [];
  corners.forEach(([x, y, r = 0], i) => {
    const p = corners[i - 1], n = corners[i + 1];
    if (!r || !p || !n) { out.push([x, y]); return; }
    const cut = (q) => { const d = Math.hypot(q[0] - x, q[1] - y), k = Math.min(r, d * 0.49) / d; return [lerp(x, q[0], k), lerp(y, q[1], k)]; };
    const a = cut(p), b = cut(n);
    for (let s = 0; s <= steps; s++) { const t = s / steps, u = 1 - t; out.push([u * u * a[0] + 2 * u * t * x + t * t * b[0], u * u * a[1] + 2 * u * t * y + t * t * b[1]]); }
  });
  return out;
}

/** Spin an outline around the upright axis. Going outward on top, the skin looks up; going up, it looks inward. */
export function spin(line, sides = 96) {
  const n = line.length, pos = [], nor = [], uv = [], idx = [], tan = [], len = [0];
  for (let i = 1; i < n; i++) len.push(len[i - 1] + Math.hypot(line[i][0] - line[i - 1][0], line[i][1] - line[i - 1][1]));
  for (let i = 0; i < n; i++) {
    const a = line[Math.max(0, i - 1)], b = line[Math.min(n - 1, i + 1)], dx = b[0] - a[0], dy = b[1] - a[1], m = Math.hypot(dx, dy) || 1;
    for (let k = 0; k <= sides; k++) {
      const t = (k / sides) * TAU, s = Math.sin(t), c = Math.cos(t);
      pos.push(line[i][0] * s, line[i][1], line[i][0] * c); nor.push((-dy / m) * s, dx / m, (-dy / m) * c); uv.push(k / sides, len[i] / len[n - 1]); tan.push(c, 0, -s, 1);
      if (i && k) { const q = i * (sides + 1) + k, p = q - sides - 1; idx.push(p - 1, q - 1, q, p - 1, q, p); }
    }
  }
  const g = build(pos, idx, uv, nor);
  g.setAttribute("tangent", new BufferAttribute(new Float32Array(tan), 4));      // which way the steel was brushed
  return g;
}

/** A round piece of food seen from above: `high(x, z)` is its surface, `edge(angle)` how far it reaches. */
export function patch({ r, high, edge = () => 1, thick = 0, rings = 34, sides = 84 }) {
  const pos = [], uv = [], idx = [], last = rings + (thick ? 2 : 0);
  for (let i = 0; i <= last; i++) for (let k = 0; k <= sides; k++) {
    const t = (k / sides) * TAU, reach = r * edge(t), q = Math.min(1, i / rings) * reach, inner = i > rings ? (i === last ? 0.97 : 1.006) : 1;
    const x = Math.sin(t) * q * inner, z = Math.cos(t) * q * inner;
    pos.push(x, high(x, z, q / reach) - (i > rings ? thick * (i === last ? 1 : 0.5) : 0), z); uv.push(0.5 + x / (2.2 * r), 0.5 - z / (2.2 * r));
    if (i && k) { const b = i * (sides + 1) + k, a = b - sides - 1; if (i > 1) idx.push(a - 1, b - 1, a); idx.push(a, b - 1, b); }
  }
  const g = build(pos, idx, uv); g.computeVertexNormals();
  const n = g.attributes.normal;                       // the first and the last corner of a ring are the same place
  for (let i = 0; i <= last; i++) { const a = i * (sides + 1), b = a + sides; n.setXYZ(b, n.getX(a), n.getY(a), n.getZ(a)); }
  for (let k = 0; k <= sides; k++) n.setXYZ(k, 0, 1, 0);
  return g;
}

export function build(pos, idx, uv, nor) {
  const g = new BufferGeometry();
  g.setAttribute("position", new BufferAttribute(new Float32Array(pos), 3));
  if (nor) g.setAttribute("normal", new BufferAttribute(new Float32Array(nor), 3));
  if (uv) g.setAttribute("uv", new BufferAttribute(new Float32Array(uv), 2));
  g.setIndex(new BufferAttribute(pos.length / 3 > 65535 ? new Uint32Array(idx) : new Uint16Array(idx), 1));
  return g;
}

/** Paint a picture and use it as a skin. */
export function painted(w, h, paint, { color = true, aniso = 8 } = {}) {
  const c = Object.assign(document.createElement("canvas"), { width: w, height: h });
  paint(c.getContext("2d"), w, h);
  const t = new CanvasTexture(c);
  if (color) t.colorSpace = SRGBColorSpace;
  t.anisotropy = aniso;
  return t;
}

/** Thousands of soft spots: the quickest way from a flat colour to something you would eat. */
export function spots(x, w, rnd, n, colors, [small, big], alpha = 0.5, inside = 0.5) {
  for (let i = 0; i < n; i++) {
    const a = rnd() * TAU, d = Math.sqrt(rnd()) * inside * w, r = small + rnd() ** 2 * (big - small);
    x.globalAlpha = alpha * (0.4 + rnd() * 0.6); x.fillStyle = colors[Math.floor(rnd() * colors.length)];
    x.beginPath(); x.ellipse(w / 2 + Math.cos(a) * d, w / 2 + Math.sin(a) * d, r, r * (0.55 + rnd() * 0.45), rnd() * 3, 0, TAU); x.fill();
  }
  x.globalAlpha = 1;
}

export function add(parent, geometry, material, x = 0, y = 0, z = 0, shadow = true) {
  const m = new Mesh(geometry, material);
  m.position.set(x, y, z); m.castShadow = shadow; m.receiveShadow = true;
  parent.add(m);
  return m;
}
