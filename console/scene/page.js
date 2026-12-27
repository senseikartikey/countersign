import * as THREE from "three/webgpu";
import { WebGPUPathTracer } from "three-gpu-pathtracer/webgpu";
import { SPOTS, STATIONS, build } from "./room.js";

const GREY = new THREE.Color("#5c5f60");

/** lit: "all", or the name of one station. The others go grey and dark. */
function light({ scene, materials }, lit, alone) {
  const all = lit === "all";
  for (const m of materials) {
    const { station, colour, glow } = m.userData;
    const on = all || station === lit;
    const grey = station === "shell" ? 0.8 : 0.95;
    m.color.copy(colour);
    if (!on) { const l = colour.r * 0.3 + colour.g * 0.55 + colour.b * 0.15; m.color.lerp(GREY.clone().multiplyScalar(station === "shell" ? 0.75 : 0.3 + l * 0.8), grey); }
    m.emissiveIntensity = glow * (on ? 1 : station === "shell" ? (colour.b < 0.5 ? 0.75 : 0.02) : 0.02);
  }
  const lamp = (w, h, colour, power, at, to) => { const a = new THREE.RectAreaLight(colour, power, w, h); a.position.set(...at); a.lookAt(...to); a.visibleToCameraRays = false; scene.add(a); };
  lamp(9, 9, "#ffeeda", all ? 3.2 : 0.42, [5, 13, 6], [0, 0, 0]);
  lamp(7, 7, "#cfe0ff", all ? 1.1 : 0.4, [11, 7, 10], [0, 1, 0]);
  if (alone) { lamp(12, 12, "#fff4e4", 2.4, [14, 9, 2], [0, 1, 0]); lamp(12, 12, "#fff4e4", 4.2, [2, 9, 14], [0, 1, 0]); }
  if (!all && SPOTS[lit]) { const { lamp: at, size } = SPOTS[lit]; lamp(size[0], size[1], "#fff0dc", lit === "detector" ? 5 : 11, [at[0], at[1] + 1.6, at[2]], [at[0], 0, at[2] - 0.01]); }
}

window.shoot = async ({ lit, alone, width, height, samples }) => {
  const room = build();
  const { scene, groups } = room;
  light(room, lit, alone);
  const dir = new THREE.Vector3(1, 0.86, 1).normalize();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 200);
  let centre = new THREE.Vector3(-0.17, 2.42, -0.17), half = 8.75;
  if (alone) {
    for (const [k, g] of Object.entries(groups)) if (k !== alone) scene.remove(g);
    const b = new THREE.Box3().setFromObject(groups[alone]);
    const size = b.getSize(new THREE.Vector3());
    b.getCenter(centre);
    half = Math.max((size.x + size.z) * 0.36, size.y * 0.42 + (size.x + size.z) * 0.19) + 0.12;
  }
  const aspect = width / height;
  Object.assign(camera, { left: -half, right: half, top: half / aspect, bottom: -half / aspect });
  camera.position.copy(centre).addScaledVector(dir, 60);
  camera.lookAt(centre);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();

  const renderer = new THREE.WebGPURenderer({ antialias: false, alpha: true });
  renderer.setPixelRatio(1);
  renderer.setSize(width, height);
  renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = alone ? 1.5 : lit === "all" ? 1.6 : 1.35;
  document.body.append(renderer.domElement);
  await renderer.init();
  const tracer = new WebGPUPathTracer(renderer);
  Object.assign(tracer, { maxSamples: samples, renderDelay: 0, fadeDuration: 0, dynamicLowRes: false, maxBounces: 9, clampIndirect: 4, targetFrameTime: 120, transmissiveBackground: 1 });
  await tracer.setScene(scene, camera);
  const done = new Promise((r) => tracer.addEventListener("complete", r));
  let over = false;
  done.then(() => { over = true; });
  while (!over) { tracer.renderSample(); await new Promise(requestAnimationFrame); }
  tracer.renderSample();
  const blob = await new Promise((r) => renderer.domElement.toBlob(r, "image/png"));
  const spots = Object.fromEntries(STATIONS.map((s) => { const v = new THREE.Vector3(...SPOTS[s].label).project(camera); return [s, [+(((v.x + 1) / 2) * 100).toFixed(2), +(((1 - v.y) / 2) * 100).toFixed(2)]]; }));
  renderer.domElement.remove();
  const url = await new Promise((r) => { const f = new FileReader(); f.onload = () => r(f.result); f.readAsDataURL(blob); });
  return { url, spots };
};
window.ready = true;
