// Everything made of steel, and the room it mirrors.
import { Scene, Mesh, Group, BoxGeometry, PlaneGeometry, MeshBasicMaterial, MeshPhysicalMaterial, MeshStandardMaterial, ExtrudeGeometry, Shape, PMREMGenerator, DoubleSide, Color } from "../vendor/three.js";
import { TAU, add, build, clamp, noise, outline, painted, spin } from "./kit.js";

export const PLATE = { base: 2.78, ring: 3.3, out: 3.76, rim: 0.4 };
export const BOWL = { r: 0.95, h: 0.8 };

/** The room in the reflections: dark, with a window, a long lamp and a warm card. Never seen itself. */
export function kitchen(renderer, wallpaper) {
  const room = new Scene(), box = new BoxGeometry(1, 1, 1), sheet = new PlaneGeometry(1, 1);
  const wall = new Mesh(box, new MeshBasicMaterial({ color: new Color(wallpaper, wallpaper * 1.1, wallpaper * 1.12), side: DoubleSide })); wall.scale.set(30, 18, 30); room.add(wall);
  const lamp = (x, y, z, w, h, v, tint = [1, 1, 1]) => {
    const m = new Mesh(sheet, new MeshBasicMaterial({ color: new Color(...tint.map((c) => c * v)), side: DoubleSide }));
    m.position.set(x, y, z); m.scale.set(w, h, 1); m.lookAt(0, 0, 0); room.add(m);
  };
  lamp(-8, 7.5, -4, 5.5, 6, 9, [1, 0.97, 0.92]);        // the window, back left
  lamp(5, 8.5, -7.5, 9, 1.3, 11);                       // the long lamp over the counter
  lamp(11, 4, 5, 2.2, 7, 3.2, [0.86, 0.94, 1]);         // a cool edge on the right
  lamp(-3, 5, 12, 9, 2.2, 1.9, [1, 0.9, 0.8]);          // the warm wall behind the viewer
  lamp(0, 8.9, 1, 7, 5, 0.55);
  const pm = new PMREMGenerator(renderer), map = pm.fromScene(room, 0.018).texture;
  pm.dispose();
  return map;
}

/** Spun steel: fine circles that never quite close. `deep` is how far they are cut. */
function lines(bands, seed) {
  return painted(256, 1024, (x, w, h) => {
    const im = x.createImageData(w, h);
    for (let j = 0; j < h; j++) {
      const row = noise(0, j * 0.9, seed) * 0.5 + noise(3, j * 0.23, seed) * 0.3 + noise(5, (j / h) * bands, seed) * 0.35;
      for (let i = 0; i < w; i++) {
        const v = clamp(0.66 + row * 0.2 + noise((i / w) * 5, j * 0.05, seed + 2) * 0.03) * 255, o = (j * w + i) * 4;
        im.data[o] = im.data[o + 1] = im.data[o + 2] = v; im.data[o + 3] = 255;
      }
    }
    x.putImageData(im, 0, 0);
  }, { color: false, aniso: 16 });
}

export function steels() {
  const wide = lines(14, 1), fine = lines(9, 4);
  const spun = new MeshPhysicalMaterial({ color: "#d3d9d8", metalness: 1, roughness: 0.4, roughnessMap: wide, bumpMap: wide, bumpScale: 0.35, anisotropy: 0.82 });
  const bright = new MeshPhysicalMaterial({ color: "#dfe4e3", metalness: 1, roughness: 0.27, roughnessMap: fine, bumpMap: fine, bumpScale: 0.2, anisotropy: 0.6 });
  const lid = new MeshPhysicalMaterial({ color: "#d9dfde", metalness: 1, roughness: 0.3, roughnessMap: fine, bumpMap: fine, bumpScale: 0.3, anisotropy: 0.7 });
  const track = new MeshStandardMaterial({ color: "#1c2223", metalness: 0.6, roughness: 0.55 });
  const blade = new MeshPhysicalMaterial({ color: "#3d484b", metalness: 1, roughness: 0.36, anisotropy: 0.6 });
  const beet = new MeshPhysicalMaterial({ color: "#c23868", roughness: 0.36, clearcoat: 0.6, clearcoatRoughness: 0.18, emissive: "#e8588a", emissiveIntensity: 0.26, envMapIntensity: 0.35 });
  return { spun, bright, lid, track, blade, beet };
}

export function makePlate(m) {
  const g = new Group(), { base, out, rim } = PLATE;
  add(g, spin(outline([[0.001, 0], [base * 0.8, 0, 0.03], [base * 0.815, 0.028, 0.03], [base * 0.835, 0, 0.03], [base, 0, 0.22], [2.98, 0.31, 0.1], [3.08, 0.34, 0.03], [3.12, 0.3, 0.02], [3.48, 0.33, 0.02], [3.52, 0.385, 0.03],
    [out - 0.06, rim, 0.05], [out, rim - 0.03, 0.05], [out - 0.03, rim - 0.12, 0.05], [2.98, 0.2, 0.1], [base - 0.02, -0.07, 0.2], [0.001, -0.07]]), 160), m.spun);
  add(g, spin(outline([[3.125, 0.306], [3.475, 0.336]]), 128), m.track, 0, 0.002, 0, false);
  return g;
}

/** The day around the rim. It starts at the top and runs clockwise, as in the icon. */
export function makeRing(m) {
  const g = new Group(), N = 300, S = 9, half = 0.132, high = 0.075, y = 0.315;
  const pos = [], nor = [], idx = [], uv = [];
  for (let i = 0; i <= N; i++) for (let k = 0; k < S; k++) {
    const a = (i / N) * TAU, t = (k / (S - 1)) * Math.PI, r = PLATE.ring - Math.cos(t) * half, s = Math.sin(a), c = -Math.cos(a), out = -Math.cos(t) * high, up = Math.sin(t) * half, l = Math.hypot(out, up) || 1;
    pos.push(r * s, y + Math.sin(t) * high, r * c); nor.push((out / l) * s, up / l, (out / l) * c); uv.push(i / N, k / S);
    if (i && k) { const q = i * S + k, p = q - S; idx.push(p - 1, q, p, p - 1, q - 1, q); }
  }
  const arc = add(g, build(pos, idx, uv, nor), m.beet, 0, 0, 0, false);
  const dome = spin(outline([[0.001, high], [half * 0.5, high * 0.87], [half * 0.87, high * 0.5], [half, 0]]), 24);
  const caps = [0, 1].map(() => add(g, dome, m.beet, 0, y, 0, false));
  const set = (cap, a) => cap.position.set(PLATE.ring * Math.sin(a), y, -PLATE.ring * Math.cos(a));
  return { g, fill(p) { p = clamp(p, 0, 1); g.visible = p > 0.002; arc.geometry.setDrawRange(0, Math.round(p * N) * (S - 1) * 6); set(caps[0], 0); set(caps[1], p * TAU); } };
}

let bowlShape;
export function makeBowl(m) {
  const g = new Group(), { r, h } = BOWL;
  bowlShape ||= spin(outline([[0.001, 0.05], [0.56, 0.05, 0.2], [r - 0.1, h - 0.1, 0.12], [r - 0.045, h - 0.01, 0.04], [r + 0.02, h, 0.03], [r + 0.035, h - 0.05, 0.03], [r - 0.045, h - 0.08, 0.03],
    [r - 0.09, h - 0.2, 0.05], [r - 0.12, h - 0.215, 0.02], [r - 0.13, h - 0.26, 0.02], [0.62, 0.05, 0.12], [0.5, 0, 0.04], [0.001, 0]]), 96);
  add(g, bowlShape, m.bright);
  return g;
}
/** How wide the inside of a bowl is at a height. */
export const bowlAt = (y) => 0.6 + ((BOWL.r - 0.1 - 0.6) * (y - 0.08)) / (BOWL.h - 0.18);

export function makeLid(m) {
  const g = new Group(), R = 2.86, H = 1.42, dome = [];
  for (let i = 0; i <= 30; i++) { const t = (i / 30) * Math.PI * 0.5; dome.push([Math.max(0.001, Math.sin(t) ** 0.86 * R), 0.16 + Math.cos(t) ** 1.1 * H]); }
  add(g, spin([...dome, [R + 0.02, 0.1], [R + 0.06, 0.03], [R + 0.02, 0], [R - 0.06, 0.02], [R - 0.08, 0.14]], 144), m.lid);
  add(g, spin(outline([[0.001, 0.52], [0.2, 0.51, 0.1], [0.27, 0.4, 0.1], [0.2, 0.26, 0.1], [0.09, 0.2, 0.05], [0.1, 0.05, 0.04], [0.3, 0, 0.02]]), 48), m.bright, 0, H + 0.13, 0);
  return g;
}

/** Nine blades. Each one lies over its neighbour because it is tilted a little, all the way round. */
export function makeIris(m) {
  const g = new Group(), N = 9, s = new Shape();
  s.moveTo(0, -7); s.quadraticCurveTo(-0.13, 0, 0, 7); s.lineTo(7, 7); s.lineTo(7, -7); s.lineTo(0, -7);
  const geo = new ExtrudeGeometry(s, { depth: 0.004, bevelEnabled: true, bevelSize: 0.006, bevelThickness: 0.006, bevelSegments: 2, curveSegments: 20 });
  const arms = Array.from({ length: N }, () => { const arm = new Group(), blade = add(arm, geo, m.blade, 0, 0, 0, false); blade.receiveShadow = false; blade.rotation.x = 0.055; g.add(arm); return { arm, blade }; });
  g.visible = false;
  return { g, set(open) { arms.forEach(({ arm, blade }, i) => { arm.rotation.z = (i / N) * TAU + open * 0.75; blade.position.x = open + 0.06 * clamp(open * 6) - 0.004; }); } };
}
