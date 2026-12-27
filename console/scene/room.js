// The data room of the public site. Every station is one part of the real system, and stands
// where the walk on the home page needs it. Units are roughly half a metre.
import * as THREE from "three/webgpu";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";

export const STATIONS = ["detector", "agent", "sandbox", "verifier", "records", "person", "main"];
export const COLOURS = {
  shell: "#e6dccb", floor: "#cfc8bb", trim: "#8d877b", steel: "#a9aaa6", dark: "#23262a", black: "#111315", paper: "#fbf8ef",
  agent: "#ff6f1f", agentDark: "#c94a08", verifier: "#b9ec3c", verifierDark: "#6f9a14", person: "#7fd0bd", personDark: "#3f8f7e",
  main: "#1f7f78", mainDark: "#0f4a47", records: "#e9b949", recordsDark: "#a87d1c", linen: "#f3f0e8", blanket: "#8fb7d8", red: "#ff2f3f", wood: "#9b6a3f",
};
const C = COLOURS;

/** Every material remembers which station it belongs to, so that a station can be lit alone. */
export function build() {
  const scene = new THREE.Scene();
  const materials = [];
  const groups = Object.fromEntries(["shell", ...STATIONS].map((s) => { const g = new THREE.Group(); g.name = s; scene.add(g); return [s, g]; }));
  let station = "shell";

  const mat = (colour, o = {}) => {
    const { glow = 0, glowColour = colour, map, ...rest } = o;
    const m = new THREE.MeshPhysicalMaterial({ color: colour, roughness: 0.55, metalness: 0, ...rest });
    if (map) { m.map = map; if (glow) { m.emissiveMap = map; m.emissive = new THREE.Color("#ffffff"); m.color = new THREE.Color("#000000"); m.map = null; } }
    else if (glow) m.emissive = new THREE.Color(glowColour);
    m.emissiveIntensity = glow;
    m.userData = { station, colour: m.color.clone(), glow };
    materials.push(m);
    return m;
  };
  const put = (geo, m, x, y, z, rot) => {
    const o = new THREE.Mesh(geo, m);
    o.position.set(x, y, z);
    if (rot) o.rotation.set(...rot);
    groups[station].add(o);
    return o;
  };
  /** A rounded box standing on y. */
  const box = (w, h, d, m, x, y, z, { r = 0.05, rot } = {}) => put(new RoundedBoxGeometry(w, h, d, 4, Math.min(r, w / 2.05, h / 2.05, d / 2.05)), m, x, y + h / 2, z, rot);
  const tube = (r, h, m, x, y, z, { rot, r2 = r, seg = 40 } = {}) => put(new THREE.CylinderGeometry(r2, r, h, seg), m, x, y + h / 2, z, rot);
  const ball = (r, m, x, y, z) => put(new THREE.SphereGeometry(r, 40, 28), m, x, y, z);
  const rod = (a, b, r, m) => {
    const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A);
    const o = new THREE.Mesh(new THREE.CapsuleGeometry(r, d.length(), 10, 28), m);
    o.position.copy(A).addScaledVector(d, 0.5);
    o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
    groups[station].add(o);
    return o;
  };
  const pipe = (points, r, m) => put(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)), false, "catmullrom", 0.12), 90, r, 16), m, 0, 0, 0);

  /** Something drawn flat: a screen, a chart, a sheet of paper. */
  const drawn = (w, h, draw, k = 200) => {
    const c = document.createElement("canvas");
    c.width = Math.round(w * k); c.height = Math.round(h * k);
    const g = c.getContext("2d");
    g.scale(k, k);
    draw(g, w, h);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    return t;
  };
  const face = (w, h, m, x, y, z, rot) => put(new THREE.PlaneGeometry(w, h), m, x, y, z, rot);
  const text = (g, s, x, y, size, fill, { weight = 600, align = "left", font = "Menlo" } = {}) => { g.font = `${weight} ${size}px ${font}`; g.fillStyle = fill; g.textAlign = align; g.fillText(s, x, y); };

  // ---------------------------------------------------------------- the room itself
  const S = 6, H = 5.1, T = 0.34;
  const shell = mat(C.shell, { roughness: 0.82 }), edge = mat("#bdb6a9", { roughness: 0.8 });
  const tiles = drawn(12, 12, (g) => {
    g.fillStyle = "#cbc4b6"; g.fillRect(0, 0, 12, 12);
    for (let i = 0; i < 12; i++) for (let j = 0; j < 12; j++) { const v = ((i * 7 + j * 13) % 5) * 1.6; g.fillStyle = `rgb(${201 + v},${194 + v},${181 + v})`; g.fillRect(i + 0.012, j + 0.012, 0.976, 0.976); }
  }, 170);
  box(2 * S + T, T, 2 * S + T, edge, -T / 2, -T, -T / 2, { r: 0.07 });
  face(2 * S, 2 * S, mat("#ffffff", { map: tiles, roughness: 0.32, clearcoat: 0.35, clearcoatRoughness: 0.25 }), 0, 0.004, 0, [-Math.PI / 2, 0, 0]);
  box(T, H, 2 * S + T, shell, -S - T / 2, 0, -T / 2, { r: 0.07 });
  box(2 * S + T, H, T, shell, -T / 2, 0, -S - T / 2, { r: 0.07 });
  const trim = mat(C.trim, { roughness: 0.6 });
  box(0.07, 0.24, 2 * S - 0.1, trim, -S + 0.035, 0, 0, { r: 0.02 }); box(2 * S - 0.1, 0.24, 0.07, trim, 0, 0, -S + 0.035, { r: 0.02 });
  const stripe = mat("#8fb3a8", { roughness: 0.7 });
  box(0.02, 0.16, 2 * S - 0.02, stripe, -S + 0.01, 1.62, 0, { r: 0.005 }); box(2 * S - 0.02, 0.16, 0.02, stripe, 0, 1.62, -S + 0.01, { r: 0.005 });

  // Lamps and pipes on the walls
  const lamp = mat("#fff1d6", { glow: 7, glowColour: "#ffd9a0" }), cap = mat("#5d5a54", { roughness: 0.4, metalness: 0.6 });
  for (const z of [-3.6, 0.2, 3.9]) { rod([-S + 0.2, 4.72, z - 0.72], [-S + 0.2, 4.72, z + 0.72], 0.07, lamp); for (const e of [-0.85, 0.85]) box(0.26, 0.18, 0.12, cap, -S + 0.13, 4.63, z + e, { r: 0.03 }); }
  for (const x of [-3.7, 0.2, 3.9]) { rod([x - 0.72, 4.72, -S + 0.2], [x + 0.72, 4.72, -S + 0.2], 0.07, lamp); for (const e of [-0.85, 0.85]) box(0.12, 0.18, 0.26, cap, x + e, 4.63, -S + 0.13, { r: 0.03 }); }
  const pipeMat = mat("#c9c2b4", { roughness: 0.35, metalness: 0.15 });
  pipe([[-S + 0.14, 4.35, S - 0.3], [-S + 0.14, 4.35, 0], [-S + 0.14, 4.35, -S + 0.5], [-S + 0.5, 4.35, -S + 0.14], [0, 4.35, -S + 0.14], [S - 0.3, 4.35, -S + 0.14]], 0.06, pipeMat);

  // The line on the floor that the repair follows from station to station
  const track = mat("#d6ff8a", { glow: 1.6, glowColour: "#c4ff5a" });
  const route = [[-3.35, -1.2], [-3.35, 0.35], [1.2, 0.35], [1.2, 2.45], [1.75, 2.45]], back = [[1.9, 4.55], [5.5, 4.55], [5.5, -4.3]];
  for (const way of [route, back]) for (let i = 1; i < way.length; i++) {
    const [[a, b], [c, d]] = [way[i - 1], way[i]];
    box(Math.abs(c - a) + 0.09, 0.016, Math.abs(d - b) + 0.09, track, (a + c) / 2, 0.002, (b + d) / 2, { r: 0.006 });
  }

  // ---------------------------------------------------------------- 1. the ward, and the report that looks wrong
  station = "detector";
  const frame = mat(C.dark, { roughness: 0.35 }), steel = mat("#c9cbc8", { roughness: 0.28, metalness: 0.85 }), linen = mat(C.linen, { roughness: 0.9 }), blanket = mat(C.blanket, { roughness: 0.95 }), plastic = mat("#e9e7df", { roughness: 0.45 });
  box(0.16, 2.35, 4.15, frame, -S + 0.12, 2.0, -3.15, { r: 0.06 });
  face(3.95, 2.15, mat("#ffffff", { glow: 0.85, map: drawn(3.95, 2.15, (g, w, h) => {
    g.fillStyle = "#10151a"; g.fillRect(0, 0, w, h);
    text(g, "Arrivals per day", 0.2, 0.33, 0.17, "#e8ecea"); text(g, "TESTS PASS", w - 0.2, 0.33, 0.13, "#b9ec3c", { align: "right" });
    const v = [148, 153, 150, 146, 155, 151, 149, 152, 188, 195, 199, 197, 203, 196];
    v.forEach((n, i) => { const bh = (n - 90) / 120 * 1.3, x = 0.22 + i * 0.253; g.fillStyle = i > 7 ? "#ff1428" : "#7d8a8c"; g.fillRect(x, h - 0.22 - bh, 0.17, bh); });
    g.strokeStyle = "#dfe6e4"; g.lineWidth = 0.022; g.setLineDash([0.07, 0.06]); const y = h - 0.22 - (151 - 90) / 120 * 1.3; g.beginPath(); g.moveTo(0.2, y); g.lineTo(w - 0.16, y); g.stroke();
  }) }), -S + 0.205, 3.175, -3.15, [0, Math.PI / 2, 0]);
  const beacon = mat(C.red, { glow: 2.2, glowColour: "#ff0014", roughness: 0.2 });
  tube(0.14, 0.1, frame, -S + 0.32, 4.36 - 0.0, -5.0); ball(0.13, beacon, -S + 0.32, 4.52, -5.0);
  for (const z of [2.0, 4.6]) {
    // a bed, its head against the wall
    box(2.75, 0.16, 1.24, steel, -4.35, 0.52, z, { r: 0.05 });
    box(2.7, 0.26, 1.18, linen, -4.35, 0.68, z, { r: 0.12 });
    box(1.75, 0.13, 1.27, blanket, -3.9, 0.87, z, { r: 0.06 }); box(0.3, 0.05, 1.28, linen, -4.7, 0.985, z, { r: 0.02 });
    box(0.58, 0.2, 0.86, linen, -5.3, 0.93, z, { r: 0.095, rot: [0, 0, 0.12] });
    box(0.12, 1.05, 1.28, plastic, -5.78, 0.42, z, { r: 0.05 }); box(0.1, 0.72, 1.28, plastic, -2.95, 0.42, z, { r: 0.05 });
    for (const [dx, dz] of [[-1.2, -0.5], [-1.2, 0.5], [1.2, -0.5], [1.2, 0.5]]) { rod([-4.35 + dx, 0.5, z + dz], [-4.35 + dx, 0.2, z + dz], 0.035, steel); put(new THREE.TorusGeometry(0.085, 0.045, 14, 28), frame, -4.35 + dx, 0.13, z + dz); }
    for (const dz of [-0.66, 0.66]) { rod([-4.9, 1.16, z + dz], [-3.7, 1.16, z + dz], 0.028, steel); for (const dx of [-0.55, 0, 0.55]) rod([-4.3 + dx, 0.64, z + dz], [-4.3 + dx, 1.16, z + dz], 0.02, steel); }
    // patient monitor on the wall
    box(0.2, 0.62, 0.86, frame, -S + 0.24, 1.98, z - 0.2, { r: 0.05 });
    face(0.76, 0.52, mat("#fff", { glow: 1.9, map: drawn(0.76, 0.52, (g, w, h) => { g.fillStyle = "#0b1114"; g.fillRect(0, 0, w, h); [["#b9ec3c", 0.14], ["#59d8ff", 0.29], ["#ffc23d", 0.42]].forEach(([c, y], k) => { g.strokeStyle = c; g.lineWidth = 0.014; g.beginPath(); for (let i = 0; i <= 60; i++) { const p = i % 20; const d = k ? Math.sin(i / 3) * 0.022 : p === 8 ? -0.09 : p === 9 ? 0.05 : 0; g.lineTo(0.03 + i * 0.0085, y + d); } g.stroke(); text(g, ["82", "97", "16"][k], w - 0.03, y + 0.04, 0.1, c, { align: "right" }); }); }, 420) }), -S + 0.346, 2.29, z - 0.2, [0, Math.PI / 2, 0]);
    // drip stand
    rod([-5.35, 0.1, z - 0.98], [-5.35, 2.35, z - 0.98], 0.024, steel); tube(0.24, 0.05, frame, -5.35, 0, z - 0.98); rod([-5.35, 2.35, z - 1.16], [-5.35, 2.35, z - 0.8], 0.018, steel);
    box(0.09, 0.42, 0.26, mat("#d7ecf5", { roughness: 0.15, transmission: 0.55, thickness: 0.1 }), -5.35, 1.86, z - 1.13, { r: 0.04 });
  }

  // ---------------------------------------------------------------- 2. the agent: an arm that can reach a copy, and nothing else
  station = "agent";
  const orange = mat(C.agent, { roughness: 0.34, clearcoat: 0.7, clearcoatRoughness: 0.18 }), joint = mat("#2b2d30", { roughness: 0.38, metalness: 0.3 }), chrome = mat("#cfd1cf", { roughness: 0.2, metalness: 0.95 });
  tube(0.86, 0.16, joint, -1.75, 0, -1.55, { r2: 0.8 }); tube(0.62, 0.42, orange, -1.75, 0.16, -1.55, { r2: 0.54 }); tube(0.47, 0.32, joint, -1.75, 0.56, -1.55);
  box(0.92, 0.86, 0.8, orange, -1.75, 0.82, -1.55, { r: 0.2 });
  const sh = [-1.75, 1.62, -1.55], el = [-1.0, 3.42, -1.7], wr = [1.17, 3.2, -1.95];
  put(new THREE.CylinderGeometry(0.42, 0.42, 1.06, 48), joint, ...sh, [Math.PI / 2, 0, 0]);
  put(new THREE.CylinderGeometry(0.3, 0.3, 1.14, 48), orange, ...sh, [Math.PI / 2, 0, 0]);
  rod(sh, el, 0.3, orange); rod([sh[0] - 0.33, sh[1] + 0.35, sh[2] + 0.1], [el[0] - 0.36, el[1] - 0.25, el[2] + 0.1], 0.06, chrome);
  put(new THREE.CylinderGeometry(0.36, 0.36, 0.86, 48), joint, ...el, [Math.PI / 2, 0, 0]);
  put(new THREE.CylinderGeometry(0.25, 0.25, 0.94, 48), orange, ...el, [Math.PI / 2, 0, 0]);
  rod(el, wr, 0.21, orange); ball(0.27, joint, ...wr); rod(wr, [1.3, 2.8, -2.0], 0.12, chrome);
  box(0.56, 0.12, 0.3, joint, 1.3, 2.64, -2.0, { r: 0.04 }); for (const dx of [-0.23, 0.23]) box(0.07, 0.4, 0.2, joint, 1.3 + dx, 2.28, -2.0, { r: 0.02 });
  box(0.36, 0.36, 0.36, mat("#ffb27d", { glow: 2.2, glowColour: "#ff7a24", roughness: 0.3 }), 1.3, 2.2, -2.0, { r: 0.05 });
  pipe([[-1.75, 1.0, -2.0], [-2.1, 1.9, -2.15], [-1.7, 3.1, -2.2], [-1.15, 3.72, -1.95], [0, 3.62, -1.95], [1.05, 3.48, -1.98]], 0.045, joint);
  // what it is thinking about
  box(1.5, 0.09, 0.72, joint, -3.4, 0.98, -2.9, { r: 0.03 }); for (const dx of [-0.65, 0.65]) box(0.08, 0.98, 0.6, joint, -3.4 + dx, 0, -2.9, { r: 0.02 });
  box(1.34, 0.86, 0.09, joint, -3.4, 1.28, -3.02, { r: 0.04 }); box(0.3, 0.24, 0.1, joint, -3.4, 1.06, -3.05, { r: 0.02 });
  face(1.24, 0.76, mat("#fff", { glow: 1.8, map: drawn(1.24, 0.76, (g, w, h) => { g.fillStyle = "#160d07"; g.fillRect(0, 0, w, h); ["select encounter_id,", "  count(*) as rows", "from int_encounters", "group by 1", "having count(*) > 1"].forEach((s, i) => text(g, s, 0.07, 0.15 + i * 0.115, 0.082, i % 2 ? "#ffc9a3" : "#ff8a42")); text(g, "48 rows", 0.07, 0.72, 0.09, "#ffffff"); }, 420) }), -3.4, 1.71, -2.972);
  box(0.86, 0.035, 0.28, mat("#3a3c40"), -3.4, 1.07, -2.68, { r: 0.012 });

  // ---------------------------------------------------------------- 3. the sandbox: a sealed glass room with a copy inside
  station = "sandbox";
  const plinth = mat("#34373b", { roughness: 0.4 }), gx = 1.3, gz = -2.05;
  box(2.35, 0.42, 2.35, plinth, gx, 0, gz, { r: 0.08 }); box(2.12, 0.05, 2.12, mat("#ecf6ff", { glow: 1.1, glowColour: "#cfe6ff" }), gx, 0.41, gz, { r: 0.02 });
  const glass = mat("#ffffff", { roughness: 0.02, transmission: 1, ior: 1.18, thickness: 0.02, attenuationColor: new THREE.Color("#bfe6ff"), attenuationDistance: 6 });
  for (const [dx, dz, w, d] of [[-0.98, 0, 0.05, 2.0], [0.98, 0, 0.05, 2.0], [0, -0.98, 1.9, 0.05], [0, 0.98, 1.9, 0.05]]) box(w, 1.55, d, glass, gx + dx, 0.46, gz + dz, { r: 0.012 });
  for (const [dx, dz] of [[-1, -1], [-1, 1], [1, -1], [1, 1]]) box(0.09, 1.62, 0.09, chrome, gx + dx * 0.99, 0.44, gz + dz * 0.99, { r: 0.02 });
  for (const s of [-1, 1]) { box(2.07, 0.08, 0.09, chrome, gx, 2.0, gz + s * 0.99, { r: 0.02 }); box(0.09, 0.08, 2.07, chrome, gx + s * 0.99, 2.0, gz, { r: 0.02 }); }
  // the copy: the same tables, small
  const sheet = [mat("#f2f5f7", { roughness: 0.5 }), mat("#a9d4f0", { roughness: 0.5 }), mat("#4f9fd1", { roughness: 0.45 })];
  [[-0.42, -0.4, 5], [0.42, -0.42, 3], [-0.4, 0.42, 4], [0.42, 0.4, 6]].forEach(([dx, dz, n]) => { for (let i = 0; i < n; i++) box(0.6, 0.1, 0.6, sheet[i % 3], gx + dx, 0.47 + i * 0.125, gz + dz, { r: 0.03 }); });

  // ---------------------------------------------------------------- 4. the verifier: a gate with no way round it
  station = "verifier";
  const lime = mat(C.verifier, { roughness: 0.36, clearcoat: 0.6, clearcoatRoughness: 0.2 }), limeDark = mat(C.verifierDark, { roughness: 0.45 }), belt = mat("#1d1f21", { roughness: 0.75 }), body = mat("#3a3d3f", { roughness: 0.4 });
  const vz = 2.45;
  box(4.1, 0.5, 1.0, body, 3.65, 0.3, vz, { r: 0.08 }); box(4.02, 0.05, 0.82, belt, 3.65, 0.79, vz, { r: 0.02 });
  for (const s of [-1, 1]) box(4.1, 0.12, 0.07, steelLike(), 3.65, 0.8, vz + s * 0.45, { r: 0.02 });
  for (const x of [1.85, 3.65, 5.45]) for (const s of [-1, 1]) box(0.16, 0.32, 0.16, body, x, 0, vz + s * 0.36, { r: 0.03 });
  for (let i = 0; i < 8; i++) box(0.025, 0.012, 0.78, body, 1.85 + i * 0.5, 0.838, vz, { r: 0.004 });
  // tunnel: two sides, a roof, light inside
  for (const s of [-1, 1]) box(1.75, 1.95, 0.34, lime, 3.65, 0.0, vz + s * 0.74, { r: 0.1 });
  box(1.75, 0.62, 1.82, lime, 3.65, 1.72, vz, { r: 0.12 });
  box(1.3, 0.14, 1.2, limeDark, 3.65, 2.32, vz, { r: 0.05 }); for (const dx of [-0.36, 0, 0.36]) box(0.2, 0.06, 0.9, body, 3.65 + dx, 2.44, vz, { r: 0.02 });
  const scan = mat("#f3ffd8", { glow: 6, glowColour: "#d4ff7a" });
  for (const dx of [-0.72, 0.72]) { box(0.05, 0.05, 1.08, scan, 3.65 + dx, 1.66, vz, { r: 0.02 }); for (const s of [-1, 1]) box(0.05, 0.8, 0.05, scan, 3.65 + dx, 0.86, vz + s * 0.55, { r: 0.02 }); }
  face(1.36, 0.98, mat("#fff", { glow: 1.6, map: drawn(1.36, 0.98, (g, w, h) => { g.fillStyle = "#11160a"; g.fillRect(0, 0, w, h); for (let i = 0; i < 10; i++) { const x = 0.09 + (i > 4) * 0.64, y = 0.17 + (i % 5) * 0.165; g.strokeStyle = "#c8ff52"; g.lineWidth = 0.026; g.beginPath(); g.moveTo(x, y); g.lineTo(x + 0.04, y + 0.045); g.lineTo(x + 0.115, y - 0.055); g.stroke(); g.fillStyle = "#7f9a55"; g.fillRect(x + 0.17, y - 0.02, 0.22 + ((i * 37) % 17) / 100, 0.035); } }, 420) }), 3.65, 1.06, vz + 0.916);
  box(0.4, 0.4, 0.4, mat("#ffb27d", { glow: 1.6, glowColour: "#ff7a24", roughness: 0.3 }), 2.1, 0.845, vz, { r: 0.05 });
  box(0.4, 0.4, 0.4, mat("#e3ffa8", { glow: 2.4, glowColour: "#b4f02c", roughness: 0.3 }), 5.2, 0.845, vz, { r: 0.05 });
  function steelLike() { return mat("#b7b9b5", { roughness: 0.3, metalness: 0.8 }); }

  // ---------------------------------------------------------------- 5. the records: what was proven, in writing
  station = "records";
  const yellow = mat(C.records, { roughness: 0.42, clearcoat: 0.3 }), yellowDark = mat(C.recordsDark, { roughness: 0.5 }), grip = mat("#2c2d2e", { metalness: 0.5, roughness: 0.35 }), paper = mat(C.paper, { roughness: 0.9 });
  [-4.55, -3.55, -2.55, -1.55].forEach((x, k) => {
    box(0.94, 2.3, 0.95, yellow, x, 0.05, -S + 0.6, { r: 0.05 });
    for (let i = 0; i < 4; i++) {
      const out = k === 2 && i === 2 ? 0.62 : 0, y = 0.14 + i * 0.55, z = -S + 1.08 + out;
      box(0.84, 0.49, 0.05, yellowDark, x, y, z, { r: 0.025 }); box(0.3, 0.05, 0.07, grip, x, y + 0.3, z + 0.045, { r: 0.02 }); box(0.26, 0.1, 0.02, paper, x, y + 0.13, z + 0.03, { r: 0.005 });
      if (out) { box(0.8, 0.34, out, yellowDark, x, y + 0.04, z - out / 2, { r: 0.02 }); for (let s = 0; s < 6; s++) box(0.68, 0.4, 0.02, s % 3 ? paper : mat("#b9ec3c"), x, y + 0.12, z - 0.09 - s * 0.085, { r: 0.006, rot: [-0.12, 0, 0] }); }
    }
  });
  box(0.7, 0.34, 0.6, paper, -4.5, 2.35, -S + 0.6, { r: 0.03 }); box(0.5, 0.2, 0.62, yellowDark, -2.4, 2.35, -S + 0.6, { r: 0.03, rot: [0, 0.2, 0] });

  // ---------------------------------------------------------------- 6. a desk, and an empty chair: the reader's
  station = "person";
  const wood = mat(C.wood, { roughness: 0.5, clearcoat: 0.2 }), mint = mat(C.person, { roughness: 0.6 }), mintDark = mat(C.personDark, { roughness: 0.5 }), px = 0.35, pz = 4.45;
  box(2.7, 0.12, 1.3, wood, px, 1.02, pz, { r: 0.05 });
  box(0.62, 0.98, 1.1, mintDark, px + 0.95, 0.04, pz, { r: 0.05 }); for (let i = 0; i < 3; i++) box(0.5, 0.26, 0.04, mint, px + 0.95, 0.1 + i * 0.3, pz + 0.56, { r: 0.02 });
  for (const s of [-1, 1]) box(0.1, 1.0, 0.1, mintDark, px - 1.2, 0, pz + s * 0.52, { r: 0.02 });
  // the form in three parts, and a pen
  face(0.62, 0.86, mat("#fff", { roughness: 0.9, map: drawn(0.62, 0.86, (g, w) => { [["#fffdf6", 0], ["#d8ff8f", 0.36], ["#a9e2d4", 0.6]].forEach(([c, y]) => { g.fillStyle = c; g.fillRect(0, y, w, 0.4); }); g.fillStyle = "#555"; for (const y of [0.09, 0.15, 0.21, 0.46]) g.fillRect(0.07, y, 0.36 + (y % 0.1), 0.02); g.fillRect(0.07, 0.31, 0.42, 0.008); g.fillRect(0.07, 0.55, 0.42, 0.008); g.fillRect(0.07, 0.78, 0.42, 0.012); }, 600) }), px - 0.25, 1.146, pz + 0.12, [-Math.PI / 2, 0, 0.12]);
  rod([px + 0.2, 1.17, pz + 0.38], [px + 0.42, 1.17, pz - 0.02], 0.022, mat("#1b3fd0", { roughness: 0.3 }));
  tube(0.15, 0.24, mat("#ff6f1f", { roughness: 0.35 }), px - 1.0, 1.14, pz - 0.3); put(new THREE.TorusGeometry(0.09, 0.026, 14, 30), mat("#ff6f1f", { roughness: 0.35 }), px - 1.17, 1.27, pz - 0.3);
  // stamp
  tube(0.15, 0.09, wood, px + 0.72, 1.14, pz + 0.3); rod([px + 0.72, 1.26, pz + 0.3], [px + 0.72, 1.42, pz + 0.3], 0.045, wood); ball(0.09, wood, px + 0.72, 1.48, pz + 0.3);
  // lamp
  tube(0.2, 0.05, grip, px + 0.95, 1.14, pz - 0.35); rod([px + 0.95, 1.2, pz - 0.35], [px + 0.72, 1.92, pz - 0.38], 0.026, grip); rod([px + 0.72, 1.92, pz - 0.38], [px + 0.26, 2.2, pz - 0.18], 0.026, grip);
  put(new THREE.ConeGeometry(0.25, 0.3, 40, 1, true), mat(C.person, { side: THREE.DoubleSide, roughness: 0.4 }), px + 0.16, 2.12, pz - 0.12, [0.12, 0, -0.25]); ball(0.085, mat("#fff3d8", { glow: 14, glowColour: "#ffd18a" }), px + 0.14, 2.03, pz - 0.11);
  // chair, turned a little, as if somebody is expected
  const cx = -1.75, cz = 4.75;
  box(0.86, 0.16, 0.86, mint, cx, 0.62, cz, { r: 0.075, rot: [0, 0.5, 0] }); box(0.14, 0.95, 0.8, mint, cx - 0.42, 0.86, cz + 0.22, { r: 0.065, rot: [0, 0.5, 0.1] });
  rod([cx, 0.6, cz], [cx, 0.2, cz], 0.05, grip); for (let i = 0; i < 5; i++) { const a = (i / 5) * Math.PI * 2; rod([cx, 0.17, cz], [cx + Math.cos(a) * 0.42, 0.11, cz + Math.sin(a) * 0.42], 0.032, grip); ball(0.06, grip, cx + Math.cos(a) * 0.42, 0.06, cz + Math.sin(a) * 0.42); }

  // ---------------------------------------------------------------- 7. main: the code and the data that count
  station = "main";
  const rack = mat(C.main, { roughness: 0.4, clearcoat: 0.35 }), rackDark = mat("#0d2625", { roughness: 0.5 }), led = [mat("#c8ff52", { glow: 7, glowColour: "#b4ff2c" }), mat("#7ff0dc", { glow: 6, glowColour: "#4fe3c8" })];
  for (let k = 0; k < 5; k++) {
    const x = 0.78 + k * 1.06;
    box(1.0, 3.0, 1.1, rack, x, 0.05, -S + 0.66, { r: 0.05 }); box(0.86, 2.78, 0.04, rackDark, x, 0.16, -S + 1.21, { r: 0.02 });
    for (let i = 0; i < 9; i++) {
      const y = 0.24 + i * 0.3;
      box(0.78, 0.24, 0.05, mat(i % 4 === 3 ? "#2f9a90" : "#1b4644", { roughness: 0.45 }), x, y, -S + 1.235, { r: 0.02 });
      for (let l = 0; l < 3; l++) if ((k * 5 + i * 3 + l * 7) % 5 !== 0) box(0.05, 0.05, 0.03, led[(k + i + l) % 3 === 0 ? 0 : 1], x - 0.29 + l * 0.1, y + 0.095, -S + 1.262, { r: 0.012 });
      box(0.3, 0.04, 0.02, rackDark, x + 0.18, y + 0.1, -S + 1.262, { r: 0.008 });
    }
  }
  box(5.3, 0.1, 0.5, mat("#8b8d8a", { metalness: 0.6, roughness: 0.4 }), 2.9, 3.6, -S + 0.62, { r: 0.03 });
  [["#ff6f1f", 0.46], ["#e9b949", 0.6], ["#7fd0bd", 0.74]].forEach(([c, z]) => pipe([[0.4, 3.74, -S + z], [2.9, 3.74, -S + z], [5.4, 3.74, -S + z]], 0.05, mat(c, { roughness: 0.5 })));
  for (let k = 0; k < 5; k++) pipe([[0.78 + k * 1.06, 3.05, -S + 0.6], [0.78 + k * 1.06, 3.4, -S + 0.6], [0.78 + k * 1.06, 3.7, -S + 0.6]], 0.045, grip);

  return { scene, groups, materials };
}

/** Where a label hangs, and where a lamp stands, for each station. */
export const SPOTS = {
  detector: { label: [-5.8, 4.55, -3.15], lamp: [-3.2, 4.6, 0.6], size: [4.4, 9] },
  agent: { label: [-1.0, 4.05, -1.7], lamp: [-1.9, 5, -1.4], size: [3.6, 3.4] },
  sandbox: { label: [1.3, 2.2, -2.0], lamp: [1.3, 5, -1.9], size: [2.6, 2.6] },
  verifier: { label: [3.65, 2.6, 2.45], lamp: [3.65, 5, 2.9], size: [4.6, 3] },
  records: { label: [-3.1, 2.75, -5.4], lamp: [-3.0, 5, -3.9], size: [4.4, 2.4] },
  person: { label: [0.45, 2.5, 4.3], lamp: [-0.3, 4.4, 5.0], size: [3.6, 2.4] },
  main: { label: [2.9, 3.95, -5.4], lamp: [2.9, 5, -3.6], size: [5.4, 2.6] },
};
