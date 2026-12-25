// Where the camera stands at each rest of the story, worked out from the window and the room the words leave.
import { Vector3 } from "../vendor/three.js";
import { lerp } from "./kit.js";

// from, to: the scroll positions it rests between. at: the point it looks at. az, el: from where, in degrees.
// fit: the width and height that must be in the picture. box: the part of the window it may use (left, top, right, bottom).
const plan = {
  wide: (hero) => [
    { from: 0, to: 0.12, at: [0, 0.1, 0.05], az: -7, el: 53, fit: [7.7, 6.7], box: hero },
    { from: 0.85, to: 1.2, at: [0, 0.2, 0], az: 0, el: 80, fit: [9.6, 9.6], box: [0.4, 0.02, 1.02, 0.98] },
    { from: 1.9, to: 2.3, at: [0.1, 2.15, 0], az: 7, el: 27, fit: [8.3, 7.5], box: [0.36, 0.07, 1.0, 0.95] },
    { from: 2.85, to: 3.3, at: [-0.05, 1.15, 0.4], az: -14, el: 38, fit: [5.0, 4.0], box: [0.47, 0.06, 1.0, 0.98] },
    { from: 3.85, to: 4.3, at: [0, 0, 0], az: 0, el: 86, fit: [7.9, 7.9], box: [0.4, 0.07, 1.0, 0.97] },
    { from: 4.85, to: 5.4, at: [0, 0.85, 0], az: 12, el: 24, fit: [8.6, 5.6], box: [0.38, 0.1, 1.0, 0.96] },
    { from: 6.0, to: 99, at: [0, 0.1, 0], az: 0, el: 68, fit: [7.9, 7.5], box: [0.4, 0.06, 1.0, 0.96] },
  ],
  tall: (hero) => [
    { from: 0, to: 0.12, at: [0, 0.1, 0.05], az: -7, el: 55, fit: [7.5, 6.6], box: hero },
    { from: 0.85, to: 1.2, at: [0, 0.2, 0], az: 0, el: 80, fit: [9.4, 9.4], box: [0.0, 0.34, 1.0, 0.98] },
    { from: 1.9, to: 2.3, at: [0, 3.3, 0], az: 7, el: 24, fit: [6.7, 11.0], box: [0.0, 0.31, 1.0, 1.0] },
    { from: 2.85, to: 3.3, at: [-0.05, 1.15, 0.4], az: -14, el: 40, fit: [4.0, 3.3], box: [0.0, 0.56, 1.0, 0.98] },
    { from: 3.85, to: 4.3, at: [0, 0, 0], az: 0, el: 86, fit: [5.7, 5.9], box: [0.0, 0.4, 1.0, 0.98] },
    { from: 4.85, to: 5.4, at: [0, 0.85, 0], az: 12, el: 26, fit: [7.9, 5.6], box: [0.0, 0.5, 1.0, 0.98] },
    { from: 6.0, to: 99, at: [0, 0.1, 0], az: 0, el: 68, fit: [7.7, 7.5], box: [0.0, 0.36, 1.0, 0.97] },
  ],
  // the empty plate at the end of the page
  end: (hero) => [{ from: 0, to: 99, at: [0, 0.1, 0], az: 0, el: 50, fit: [7.9, 6.2], box: hero }],
  low: (hero) => plan.wide(hero).map((s, i) => (i ? { ...s, box: [0.46, 0.04, 1.0, 0.98] } : s)),
};

export function shots(layout, hero, fov, aspect) {
  const tan = Math.tan((fov * Math.PI) / 360);
  const list = plan[layout](hero).map((s) => {
    const w = s.box[2] - s.box[0], h = s.box[3] - s.box[1];
    return { ...s, at: new Vector3(...s.at), d: Math.max(s.fit[0] / (w * 2 * tan * aspect), s.fit[1] / (h * 2 * tan)), x: (s.box[0] + s.box[2]) / 2 - 0.5, y: (s.box[1] + s.box[3]) / 2 - 0.5 };
  });
  const target = new Vector3();
  return {
    target,
    aim(camera, u, view, sway = [0, 0]) {
      let i = list.findIndex((s) => u <= s.to); if (i < 0) i = list.length - 1;
      const b = list[i], a = list[Math.max(0, i - 1)];
      let t = i === 0 || u >= b.from ? 1 : (u - a.to) / (b.from - a.to); t = t * t * t * (t * (t * 6 - 15) + 10);
      const az = ((lerp(a.az, b.az, t) + sway[0]) * Math.PI) / 180, el = ((lerp(a.el, b.el, t) + sway[1]) * Math.PI) / 180, d = Math.exp(lerp(Math.log(a.d), Math.log(b.d), t));
      target.lerpVectors(a.at, b.at, t);
      camera.position.set(Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)).multiplyScalar(d).add(target);
      camera.near = Math.max(0.5, d * 0.05); camera.far = d + 40;
      camera.setViewOffset(view.w, view.h, -lerp(a.x, b.x, t) * view.w, -lerp(a.y, b.y, t) * view.h, view.w, view.h);
      camera.lookAt(target); camera.updateMatrixWorld();
      return d;
    },
  };
}
