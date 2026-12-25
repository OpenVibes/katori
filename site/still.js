// Without 3D the plate is a stack of pictures, one for each food, and the ring is drawn on top of them.
import { onPlate, plate, share } from "./plate.js";

export function startStill() {
  const ring = document.querySelector("[data-ring]"), long = 100, layers = [...document.querySelectorAll("[data-layer]")];
  // the ring is seen at an angle, so a fifth of the day is not a fifth of the line
  const corners = 120, points = Array.from({ length: corners + 1 }, (_, i) => +ring.dataset.at.split(" ")[i]);
  const draw = () => {
    for (const l of layers) { const n = l.dataset.layer; l.hidden = n.startsWith("roti") ? plate.roti < +n[4] : !plate[n]; }
    const p = Math.min(1, share(plate)) * corners, i = Math.min(corners - 1, Math.floor(p)), along = points[i] + (points[i + 1] - points[i]) * (p - i);
    ring.style.strokeDasharray = `${along * long} ${long * 2}`;
  };
  onPlate(draw); draw();
}
