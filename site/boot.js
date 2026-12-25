// Decides before the first paint: with WebGL and motion the story runs in 3D, else the page stands still and is complete.
(function (d) {
  d.classList.add("js");
  try { if (!matchMedia("(prefers-reduced-motion: reduce)").matches && document.createElement("canvas").getContext("webgl2")) d.classList.add("live"); } catch (e) {}
})(document.documentElement);
