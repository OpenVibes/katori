// The whole story in one scene. The page gives it a scroll position `u` (one per rest of the story) and what is on the
// plate; everything on screen follows from those and the pointer. It draws only while something moves.
import {
  WebGLRenderer, Scene, Group, PerspectiveCamera, Mesh, Vector2, Vector3, Raycaster, ShadowMaterial, PlaneGeometry, MeshBasicMaterial, MeshStandardMaterial,
  DirectionalLight, HemisphereLight, SRGBColorSpace, NeutralToneMapping, PCFShadowMap,
} from "../vendor/three.js";
import { TAU, clamp, damp, lerp, painted, ramp, spin } from "./kit.js";
import { makeBowl, makeIris, makeLid, makePlate, makeRing, kitchen, steels } from "./steel.js";
import { RICE, ROTI, curd, dal, palak, rice, roti } from "./foods.js";
import { shots } from "./camera.js";

const FOV = 24, MAX_ROTI = 4;
// where things stand on the plate, and where they float when the photo is taken apart
const SPOT = { dal: [-1.62, -0.98], palak: [0.02, -1.74], curd: [1.64, -0.94], rice: [1.5, 1.12], roti: [-0.72, 1.06] };
const APART = {
  wide: { dal: [-2.75, 3.15, -0.9], palak: [0.15, 3.75, -1.2], curd: [2.95, 3.2, -0.9], rice: [2.3, 1.25, 1.3], roti: [-1.55, 1.25, 1.35] },
  tall: { dal: [-1.6, 6.9, -0.9], palak: [1.6, 5.6, -0.9], curd: [-1.6, 3.75, -0.4], rice: [1.7, 2.4, 0.6], roti: [-1.3, 0.75, 1.5] },
};
const BOWLS = ["dal", "palak", "curd"];

export function createScene({ canvas, small = false, dpr = 2 }) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "high-performance" });
  renderer.outputColorSpace = SRGBColorSpace; renderer.toneMapping = NeutralToneMapping; renderer.toneMappingExposure = 1.06;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = PCFShadowMap;

  const scene = new Scene(), camera = new PerspectiveCamera(FOV, 1, 0.5, 80), steel = steels();
  scene.environment = kitchen(renderer, 0.05); scene.environmentIntensity = 1;
  const sun = new DirectionalLight("#ffe9cf", 2.5), glint = new DirectionalLight("#ffffff", 1.1), sky = new HemisphereLight("#eef4f3", "#20262a", 0.28);
  sun.castShadow = true; sun.shadow.mapSize.setScalar(small ? 1024 : 2048); sun.shadow.radius = 5; sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.02;
  Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6, near: 1, far: 30 });
  scene.add(sun, sun.target, glint, glint.target, sky);

  // ------------------------------------------------------------------ the things
  const table = new Group(); scene.add(table);
  const ring = makeRing(steel); table.add(makePlate(steel), ring.g);
  const lid = makeLid(steel); table.add(lid);
  const iris = makeIris(steel); scene.add(iris.g);
  const soft = painted(128, 128, (x, w) => { const g = x.createRadialGradient(w / 2, w / 2, w * 0.16, w / 2, w / 2, w / 2); g.addColorStop(0, "rgba(4,7,8,.95)"); g.addColorStop(0.6, "rgba(4,7,8,.62)"); g.addColorStop(1, "rgba(4,7,8,0)"); x.fillStyle = g; x.fillRect(0, 0, w, w); });
  // steel has no shadow of its own to show, so what stands on it gets a drawn one
  const under = (size) => { const m = new Mesh(new PlaneGeometry(size, size).rotateX(-Math.PI / 2), new MeshBasicMaterial({ map: soft, transparent: true, depthWrite: false, opacity: 0.8 })); table.add(m); return m; };

  const items = {}, hits = [];
  const mark = (o, id) => o.traverse((c) => { if (c.isMesh) { c.userData.id = id; hits.push(c); } });
  const fill = { dal: dal(), palak: palak(), curd: curd() };
  for (const id of BOWLS) { const g = makeBowl(steel); g.add(fill[id].g); table.add(g); items[id] = { g, shade: under(2.35), at: 0, want: 0, lift: 0 }; mark(g, id); }
  { const g = rice(small ? 1300 : 2100); table.add(g); items.rice = { g, shade: under(2.5), at: 0, want: 0, lift: 0 }; mark(g, "rice"); }
  const breads = Array.from({ length: MAX_ROTI }, (_, i) => { const g = roti(i + 1); table.add(g); mark(g, "roti"); return { g, shade: under(3.1), at: 0, want: 0 }; });
  let bread = 1, breadTo = 1;

  let floor = new Mesh(new PlaneGeometry(60, 60).rotateX(-Math.PI / 2), new ShadowMaterial({ color: "#020405", opacity: 0.62 }));
  floor.position.y = -0.09; floor.receiveShadow = true; scene.add(floor);
  const pool = new Mesh(new PlaneGeometry(10.6, 10.6).rotateX(-Math.PI / 2), new MeshBasicMaterial({ map: soft, transparent: true, depthWrite: false, opacity: 0.7 }));
  pool.position.set(0.25, -0.08, 0.25); scene.add(pool);
  if (!shadowsWork()) { renderer.shadowMap.enabled = false; sun.castShadow = false; scene.remove(floor); }    // seen in Safari on iPhone: every shadow lookup says "dark"
  /** Draw nothing but the empty floor: it must come out clear. */
  function shadowsWork() {
    const seen = scene.children.filter((o) => o !== floor && !o.isLight), was = seen.map((o) => o.visible), gl = renderer.getContext(), px = new Uint8Array(4);
    for (const o of seen) o.visible = false;
    renderer.setSize(16, 16, false); camera.position.set(0, 9, 0.01); camera.lookAt(0, 0, 0);
    renderer.render(scene, camera); gl.readPixels(8, 8, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    seen.forEach((o, i) => { o.visible = was[i]; });
    return px[3] < 12;
  }

  const sheet = new Mesh(spin([[0.001, 0], [2.6, 0]], 96), new MeshStandardMaterial({ color: "#dfe5e4", roughness: 0.75, metalness: 0.15, transparent: true, opacity: 0 }));
  sheet.position.y = 0.034; sheet.receiveShadow = true; table.add(sheet);      // satin steel to read the numbers on

  // ------------------------------------------------------------------ state
  const view = { w: 1, h: 1, layout: "wide" }, ptr = { x: 0, y: 0, sx: 0, sy: 0 };
  const v = new Vector3(), v1 = new Vector3(), v2 = new Vector2(), ray = new Raycaster();
  let path = null, u = 0, uS = 0, ringTo = 0, ringAt = 0, shutTo = 1, shut = 1, over = "", ending = false;
  let running = false, raf = 0, last = 0, slow = 0, frames = 0, busy = 0, onFrame = () => {};

  const ease = (t) => 1 - (1 - t) ** 3;
  const step = (now, to, dt, time) => (now < to ? Math.min(to, now + dt / time) : Math.max(to, now - dt / time));

  function pose(dt) {
    let moving = false;
    const go = (o, key, to, time) => { const n = step(o[key], to, dt, time); if (n !== o[key]) { o[key] = n; moving = true; } };
    const calm = 1 - ramp(0.1, 0.7, uS), last = ramp(5.7, 6.1, uS), sway = Math.max(calm, last, 0.35);
    const d = path.aim(camera, uS, view, [ptr.sx * 5 * sway, -ptr.sy * 3.5 * sway]);
    table.rotation.set(ptr.sy * 0.035 * sway, 0, -ptr.sx * 0.035 * sway);

    const tall = view.layout === "tall", far = APART[tall ? "tall" : "wide"];
    const apart = ramp(1.42, 1.95, uS) * (1 - ramp(4.35, 4.85, uS)), solo = ramp(2.35, 2.85, uS), gone = ramp(3.28, 3.75, uS) * (1 - ramp(4.32, 4.7, uS)), eaten = uS > 5.58;
    const others = solo * (1 - ramp(4.32, 4.7, uS));

    BOWLS.concat("rice").forEach((id, i) => {
      const it = items[id], [x, z] = SPOT[id], a = far[id];
      go(it, "at", eaten ? 0 : it.want, eaten ? 0.01 : id === "rice" ? 0.42 : 0.5); go(it, "lift", over === id && uS < 0.12 ? 1 : 0, 0.16);
      const p = ease(it.at), lag = clamp(apart * 1.25 - i * 0.06), k = lag * lag * (3 - 2 * lag), away = others;
      it.g.position.set(lerp(x, a[0], k) + (a[0] >= 0 ? 1 : -1) * away * 5, lerp(0, a[1], k) + away * 5.5 + it.lift * 0.09, lerp(z, a[2], k) - away * 2);
      it.g.rotation.set(k * (id === "rice" ? 0.15 : 0.5), k * 0.5 * (i % 2 ? 1 : -1), k * (a[0] > 0 ? -0.1 : 0.1));
      if (id === "rice") {                                  // turned out of its bowl: it falls and settles
        const fall = 1 - p, squash = Math.sin(clamp((it.at - 0.6) / 0.4) * Math.PI) * 0.1;
        it.g.visible = it.at > 0.01; it.g.position.y += fall * 2.6; it.g.scale.set(1 + squash * 0.6, (1 - squash) * Math.min(1, 0.4 + p), 1 + squash * 0.6);
      } else fill[id].level(p);
      const high = it.g.position.y; it.g.visible = it.g.visible && !(eaten && id === "rice"); it.shade.visible = id !== "rice" || it.at > 0.6;
      it.shade.position.set(it.g.position.x + 0.07, 0.006, it.g.position.z + 0.07); it.shade.material.opacity = 0.85 * clamp(1 - high / 1.6);
      if (id !== "rice") it.g.visible = !(uS > 5.58);
      it.shade.visible &&= !(uS > 5.58) && high < 1.6;
    });

    if (Math.abs(breadTo - bread) > 0.0005) { bread = damp(bread, breadTo, 11, dt); moving = true; } else bread = breadTo;
    breads.forEach((b, i) => {
      go(b, "at", eaten ? 0 : b.want, eaten ? 0.01 : 0.5);
      const t = b.at, p = ease(t), [x, z] = SPOT.roti, a = far.roti, k = ramp(0, 1, apart), off = i * 0.13, one = solo * (1 - gone);
      const hx = x + off - 0.1, hz = z + off * 0.55 - 0.1, slap = Math.sin(clamp((t - 0.62) / 0.38) * Math.PI);
      const sx = i ? -0.1 + i * 0.1 : 0, sy = 1.05 + (i ? -0.55 * i : 0.25), sz = 0.35 - i * 0.12;       // on its own: one in front, the others under it
      b.g.visible = t > 0.01 && gone < 0.98;
      b.g.position.set(lerp(lerp(hx, a[0] + i * 0.12, k), sx, one) - gone * 7, lerp(lerp(i * 0.1, a[1] + i * 0.42, k), sy, one) + (1 - p) * 2.4 + gone * 5, lerp(lerp(hz, a[2] - i * 0.1, k), sz, one) + (1 - p) * 1.6);
      b.g.rotation.set(lerp((1 - p) * -1.1 + slap * 0.05, 0.12 + i * 0.05, k), i * 1.9 + k * 0.4, lerp(0.012 * i + slap * 0.03, 0.05 - i * 0.06, k));
      const size = Math.sqrt(bread) * 0.98; b.g.scale.set(size, Math.sqrt(bread), size);
      const high = b.g.position.y; b.shade.visible = t > 0.5 && high < 1.6; b.shade.scale.setScalar(size); b.shade.position.set(b.g.position.x + 0.06, 0.007 + i * 0.001, b.g.position.z + 0.06); b.shade.material.opacity = 0.75 * clamp(1 - high / 1.4) / (1 + i);
    });

    sheet.material.opacity = 0.94 * ramp(3.55, 3.85, uS) * (1 - ramp(4.3, 4.5, uS)); sheet.visible = sheet.material.opacity > 0.01;

    // the lid: it hangs over the plate, or lies on it. When the story goes on it always closes first.
    if (Math.abs(shutTo - shut) > 0.001) { shut = damp(shut, shutTo, 7, dt); moving = true; } else shut = shutTo;
    const come = ramp(4.5, 4.95, uS), forced = ramp(5.38, 5.52, uS), leave = ramp(5.64, 6.05, uS), closed = Math.max(shut * ramp(4.8, 5.0, uS), forced);
    lid.visible = come > 0.001 && leave < 0.999;
    lid.position.set(leave * 1.5, lerp(lerp(9, 1.75, come), 0.012, closed) + leave * leave * 9, -(1 - closed) * 0.55 * (1 - leave)); lid.rotation.set((1 - closed) * -0.3 + leave * -0.5, 0, leave * -0.35);

    ringAt = step(ringAt, ringTo, dt, 0.9 / Math.max(0.12, Math.abs(ringTo - ringAt) + 0.25)); if (ringAt !== ringTo) moving = true;
    ring.fill(ringAt);

    // the shutter hangs between the camera and the plate
    const shutIn = ramp(0.42, 0.92, uS), shutAll = ramp(1.2, 1.4, uS), open = ramp(1.44, 1.86, uS);
    iris.g.visible = uS > 0.42 && uS < 1.86;
    if (iris.g.visible) {
      const near = 5, half = near * Math.tan((FOV * Math.PI) / 360), wide = half * Math.hypot(camera.aspect, 1) * 2;
      iris.g.position.copy(path.target).sub(camera.position).setLength(near).add(camera.position); iris.g.quaternion.copy(camera.quaternion);
      const frame = (3.98 / d) * near;                                     // just wider than the plate
      iris.set(lerp(lerp(lerp(wide, frame, shutIn), 0, shutAll), wide, open));
    }

    // light: the key follows the pointer a little, and the room turns with it, so the shine slides over the steel
    sun.position.set(-7 + ptr.sx * 2.6, 8, -4 + ptr.sy * 2); glint.position.set(3 + ptr.sx * 5, 6.5, 4.5 + ptr.sy * 3);
    scene.environmentRotation.set(ptr.sy * 0.12, ptr.sx * 0.5 + uS * 0.12, 0);
    const high = clamp(apart); floor.material.opacity = 0.62 * (1 - high * 0.35);
    sun.intensity = lerp(2.5, 2.2, high);
    return moving;
  }

  function draw(dt) { const m = pose(dt); renderer.render(scene, camera); onFrame(uS); return m; }

  function frame(now) {
    raf = 0; if (!running) return;
    const t = now / 1000, real = last ? t - last : 0.016, dt = Math.min(0.05, real); last = t;
    const wasU = uS, wasX = ptr.sx, wasY = ptr.sy;
    uS = Math.abs(u - uS) < 0.0005 ? u : damp(uS, u, 9, dt);
    ptr.sx = Math.abs(ptr.x - ptr.sx) < 0.001 ? ptr.x : damp(ptr.sx, ptr.x, 5, dt); ptr.sy = Math.abs(ptr.y - ptr.sy) < 0.001 ? ptr.y : damp(ptr.sy, ptr.y, 5, dt);
    const moving = draw(dt) || wasU !== uS || wasX !== ptr.sx || wasY !== ptr.sy;
    // too slow for this device: draw fewer pixels
    if (++frames > 30 && real < 0.2) { slow = slow * 0.95 + (real > 0.026 ? 0.05 : 0); if (slow > 0.6 && dpr > 1) { dpr = Math.max(1, dpr * 0.8); slow = 0; frames = 0; size(); } }
    busy = moving ? 3 : busy - 1;
    if (busy > 0) raf = requestAnimationFrame(frame); else last = 0;
  }
  const wake = () => { busy = 3; if (running && !raf) raf = requestAnimationFrame(frame); };
  const size = () => { renderer.setPixelRatio(dpr); renderer.setSize(view.w, view.h, false); };

  function pick(x, y) {
    v2.set((x / view.w) * 2 - 1, 1 - (y / view.h) * 2); ray.setFromCamera(v2, camera);
    const hit = ray.intersectObjects(hits, false).find((h) => { for (let o = h.object; o; o = o.parent) if (!o.visible) return false; return true; });
    return hit ? hit.object.userData.id : "";
  }

  return {
    camera, renderer, scene, table, items, breads, ring, steel, floor, pool,
    resize(w, h, layout, hero) { Object.assign(view, { w, h, layout }); camera.aspect = w / h; path = shots(layout, hero, FOV, w / h); size(); wake(); },
    set onFrame(f) { onFrame = f; },
    scroll(x, jump) { u = x; if (jump) uS = x; wake(); },
    pointer(x, y, inside) { ptr.x = inside ? (x / view.w) * 2 - 1 : 0; ptr.y = inside ? (y / view.h) * 2 - 1 : 0; wake(); },
    /** What is on the plate: { roti: how many, dal, rice, curd, palak: true or false }, a roti's weight against the table's, the share of the day. */
    serve(on, weight, share, jump) {
      breads.forEach((b, i) => { b.want = i < on.roti ? 1 : 0; if (jump) b.at = b.want; });
      for (const id in items) { items[id].want = on[id] ? 1 : 0; if (jump) items[id].at = items[id].want; }
      breadTo = weight; ringTo = share; if (jump) { bread = weight; ringAt = share; } wake();
    },
    lid(closed, jump) { shutTo = closed ? 1 : 0; if (jump) shut = shutTo; wake(); },
    hover(x, y) { const id = x === null ? "" : pick(x, y); if (id !== over) { over = id; wake(); } return id; },
    pick,
    /** Where a food is on screen, for its label: the point just under it. */
    spot(id, out) {
      const o = id === "roti" ? breads[0].g : items[id].g; o.getWorldPosition(v);
      v1.setFromMatrixColumn(camera.matrixWorld, 1).multiplyScalar(id === "roti" ? -0.8 : id === "rice" ? -0.56 : -0.5); v.add(v1).project(camera);
      out.x = (v.x * 0.5 + 0.5) * view.w; out.y = (0.5 - v.y * 0.5) * view.h; return out;
    },
    /** A point on the plate, `turn` around it and `r` from its middle, on screen. */
    dial(turn, r, out) { v.set(Math.sin(turn * TAU) * r, 0.02, -Math.cos(turn * TAU) * r); table.localToWorld(v); v.project(camera); out.x = (v.x * 0.5 + 0.5) * view.w; out.y = (0.5 - v.y * 0.5) * view.h; return out; },
    draw, wake,
    get drawing() { return !!raf; },
    start() { if (!running) { running = true; last = 0; wake(); } },
    stop() { running = false; cancelAnimationFrame(raf); raf = 0; },
  };
}
