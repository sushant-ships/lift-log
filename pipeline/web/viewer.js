import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

const D2R = Math.PI / 180;
const SKIN = [0.60, 0.585, 0.57], SHORTS = [0.085, 0.095, 0.12], EYE = [0.12, 0.12, 0.14];
const PRIM = [0.93, 0.16, 0.13], SEC = [0.98, 0.56, 0.22];
const HEAT = [[0.60, 0.585, 0.57], [0.62, 0.78, 0.98], [0.25, 0.55, 0.98], [0.10, 0.30, 0.90], [0.05, 0.14, 0.62]];
const MATS = {
  frame: { color: 0x2a2f38, roughness: 0.42, metalness: 0.65 }, pad: { color: 0x15171b, roughness: 0.85, metalness: 0.0 },
  plate: { color: 0x0e0f11, roughness: 0.7, metalness: 0.1 }, steel: { color: 0xcfd3d8, roughness: 0.2, metalness: 1.0 },
  cable: { color: 0x101010, roughness: 0.5, metalness: 0.3 }, accent: { color: 0x3b82f6, roughness: 0.4, metalness: 0.2 },
};
const smooth = (t) => t * t * (3 - 2 * t);

export async function createViewer(canvas, base = './') {
  const [J, B] = await Promise.all([fetch(base + 'char.json').then(r => r.json()), fetch(base + 'char.bin').then(r => r.arrayBuffer())]);
  const view = (n, T) => { const [o, l] = J.views[n]; return new T(B.slice(o, o + l)); };
  const pos = view('pos', Float32Array), idx = view('idx', Uint16Array), mus = view('muscle', Uint8Array), sh = view('shorts', Uint8Array), eye = view('eye', Uint8Array);
  const nv = pos.length / 3, NM = J.muscles.length, NB = J.bones.length;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.92;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const scene = new THREE.Scene();
  const pm = new THREE.PMREMGenerator(renderer); scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.4;
  scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x20242c, 0.38));
  const key = new THREE.DirectionalLight(0xfff4e6, 1.9); key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -0.0005; key.shadow.normalBias = 0.02; key.shadow.radius = 5;
  Object.assign(key.shadow.camera, { left: -2.2, right: 2.2, top: 2.6, bottom: -1.2, near: 0.5, far: 12 }); scene.add(key, key.target);
  const rim = new THREE.DirectionalLight(0x9db8ff, 1.3); scene.add(rim, rim.target);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(4, 48), new THREE.ShadowMaterial({ opacity: 0.38 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  const grid = new THREE.Mesh(new THREE.RingGeometry(0.02, 2.4, 64, 1), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.035, depthWrite: false })); grid.rotation.x = -Math.PI / 2; grid.position.y = 0.001; scene.add(grid);

  // body
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setIndex(new THREE.BufferAttribute(idx, 1));
  const si = view('skinIndex', Uint8Array), sw = view('skinWeight', Uint8Array);
  geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(Uint16Array.from(si), 4));
  geo.setAttribute('skinWeight', new THREE.BufferAttribute(sw, 4, true));
  const col = new Float32Array(nv * 3); geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  geo.computeVertexNormals();
  const bones = J.bones.map((n) => { const b = new THREE.Bone(); b.name = n; return b; });
  const inv = [];
  J.bones.forEach((n, i) => {
    const h = J.head[i], p = J.parent[i];
    if (p >= 0) { const ph = J.head[p]; bones[i].position.set(h[0] - ph[0], h[1] - ph[1], h[2] - ph[2]); bones[p].add(bones[i]); } else bones[i].position.set(h[0], h[1], h[2]);
    inv.push(new THREE.Matrix4().makeTranslation(-h[0], -h[1], -h[2]));
  });
  const bodyMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.58, metalness: 0.0 });
  const body = new THREE.SkinnedMesh(geo, bodyMat); body.add(bones[0]); body.bind(new THREE.Skeleton(bones, inv), new THREE.Matrix4());
  body.castShadow = true; body.receiveShadow = true; body.frustumCulled = false; scene.add(body);
  const restRoot = J.head[0];

  function paint(fn) {
    for (let i = 0; i < nv; i++) {
      let c = sh[i] ? SHORTS : eye[i] ? EYE : fn(i);
      col[i * 3] = c[0]; col[i * 3 + 1] = c[1]; col[i * 3 + 2] = c[2];
    }
    geo.attributes.color.needsUpdate = true;
  }
  const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
  function highlight(prim, sec) {
    const pi = (prim || []).map(m => J.muscles.indexOf(m)).filter(i => i >= 0), sj = (sec || []).map(m => J.muscles.indexOf(m)).filter(i => i >= 0);
    paint((i) => {
      let a = 0, b = 0; for (const k of pi) a = Math.max(a, mus[i * NM + k]); for (const k of sj) b = Math.max(b, mus[i * NM + k]);
      a = smooth(Math.min(1, a / 200)); b = smooth(Math.min(1, b / 200)) * 0.8;
      return mix(mix(SKIN, SEC, b * (1 - a)), PRIM, a);
    });
  }
  function heat(levels) { // {muscle: 0..1}
    const lv = J.muscles.map(m => Math.max(0, Math.min(1, levels[m] || 0)));
    paint((i) => {
      let best = 0, w = 0; for (let k = 0; k < NM; k++) { const m = mus[i * NM + k]; if (m > w) { w = m; best = lv[k]; } }
      const t = smooth(Math.min(1, w / 200)); if (t <= 0 || best <= 0) return HEAT[0];
      const x = 1 + best * (HEAT.length - 2), i0 = Math.min(HEAT.length - 2, Math.floor(x));
      return mix(HEAT[0], mix(HEAT[i0], HEAT[i0 + 1], x - i0), t);
    });
  }

  // machine
  const mats = {}; for (const k in MATS) mats[k] = new THREE.MeshStandardMaterial(MATS[k]);
  const cylGeo = new THREE.CylinderGeometry(1, 1, 1, 28), sphGeo = new THREE.SphereGeometry(1, 24, 16);
  const machine = new THREE.Group(); scene.add(machine);
  function mk(p, x) {
    let m;
    if (p.k === 'box') { const r = Math.min(x[7], x[8], x[9]) * Math.min(0.5, Math.max(0.06, p.b * 0.5)); m = new THREE.Mesh(new RoundedBoxGeometry(x[7], x[8], x[9], 3, r), mats[p.m]); m.userData.box = 1; }
    else m = new THREE.Mesh(p.k === 'cyl' ? cylGeo : sphGeo, mats[p.m]);
    m.castShadow = true; m.receiveShadow = true; return m;
  }
  function place(m, x, o = 0) {
    m.position.set(x[o], x[o + 1], x[o + 2]); m.quaternion.set(x[o + 3], x[o + 4], x[o + 5], x[o + 6]);
    if (!m.userData.box) m.scale.set(x[o + 7], x[o + 8], x[o + 9]);
  }

  const camera = new THREE.PerspectiveCamera(26, 1.6, 0.1, 60);
  const controls = new OrbitControls(camera, canvas);
  controls.enablePan = false; controls.enableZoom = false; controls.enableDamping = true; controls.dampingFactor = 0.12; controls.rotateSpeed = 0.8;
  controls.minPolarAngle = 20 * D2R; controls.maxPolarAngle = 96 * D2R; controls.touches = { ONE: THREE.TOUCH.ROTATE, TWO: THREE.TOUCH.DOLLY_ROTATE };
  canvas.style.touchAction = 'pan-y';

  let ex = null, dynMeshes = [], t0 = 0, speed = 1, paused = false, phase = null, raf = 0, running = false, mode = 'ex', lastT = 0, clock = 0, camDef = null, spin = 0;
  const cache = new Map();
  async function fetchEx(id) {
    if (cache.has(id)) return cache.get(id);
    const buf = await fetch(base + 'ex/' + id + '.bin').then(r => r.arrayBuffer());
    const jl = new DataView(buf).getUint32(0, true); const meta = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, jl)));
    const f = new Float32Array(buf.slice(4 + jl)); const n = meta.n;
    const e = { meta, n, root: f.subarray(0, n * 3), quat: f.subarray(n * 3, n * 3 + n * NB * 4), dyn: f.subarray(n * 3 + n * NB * 4) };
    cache.set(id, e); return e;
  }
  let curAz = 0, curEl = 10, bbox = null, fitPts = null, padBottom = 0.14;
  function setCam(az, el, dist, tgt) {
    const a = az * D2R, e = el * D2R; curAz = az; curEl = el;
    const dir = new THREE.Vector3(Math.cos(e) * Math.sin(a), Math.sin(e), Math.cos(e) * Math.cos(a));
    if (bbox) { // frame the bounding box
      const [lo, hi] = bbox; tgt = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2];
      const right = new THREE.Vector3(Math.cos(a), 0, -Math.sin(a)), up = new THREE.Vector3().crossVectors(dir, right);
      const tv = Math.tan(camera.fov * D2R / 2), th = tv * camera.aspect; dist = 0.5; const p = new THREE.Vector3();
      const P = fitPts || [lo[0], lo[1], lo[2], hi[0], hi[1], hi[2], lo[0], hi[1], lo[2], hi[0], lo[1], hi[2]];
      let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      for (let i = 0; i < P.length; i += 3) { p.set(P[i] - tgt[0], P[i + 1] - tgt[1], P[i + 2] - tgt[2]); const x = p.dot(right), y = p.dot(up); x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
      y0 -= (y1 - y0) * padBottom; const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2; tgt = [tgt[0] + right.x * cx + up.x * cy, tgt[1] + right.y * cx + up.y * cy, tgt[2] + right.z * cx + up.z * cy];
      for (let i = 0; i < P.length; i += 3) {
        p.set(P[i] - tgt[0], P[i + 1] - tgt[1], P[i + 2] - tgt[2]);
        const z = p.dot(dir); dist = Math.max(dist, z + Math.abs(p.dot(right)) / th / 0.9, z + Math.abs(p.dot(up)) / tv / 0.9);
      }
    }
    controls.target.set(tgt[0], tgt[1], tgt[2]);
    camera.position.set(tgt[0] + dist * dir.x, tgt[1] + dist * dir.y, tgt[2] + dist * dir.z);
    camera.lookAt(controls.target); controls.update(); lights();
  }
  function lights() {
    const t = controls.target, d = new THREE.Vector3().subVectors(camera.position, t); const az = Math.atan2(d.x, d.z);
    const L = (l, da, el, r) => { l.position.set(t.x + r * Math.cos(el) * Math.sin(az + da), t.y + r * Math.sin(el), t.z + r * Math.cos(el) * Math.cos(az + da)); l.target.position.copy(t); };
    L(key, 0.75, 0.9, 5); L(rim, 2.7, 0.5, 5);
  }
  function fit() {
    const w = canvas.clientWidth || canvas.width, h = canvas.clientHeight || canvas.height;
    if (canvas.width !== Math.round(w * renderer.getPixelRatio()) || canvas.height !== Math.round(h * renderer.getPixelRatio())) renderer.setSize(w, h, false);
    const asp = w / h; if (Math.abs(asp - camera.aspect) > 0.01) { camera.aspect = asp; camera.fov = 24; camera.updateProjectionMatrix(); if (camDef || mode === 'heat') setCam(curAz, curEl, 5.6, [0, 0.9, 0]); } camera.aspect = asp;
    camera.fov = 24; camera.updateProjectionMatrix();
  }
  const qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
  function pose(s) {
    const e = ex, x = Math.max(0, Math.min(1, s)) * (e.n - 1), i0 = Math.min(e.n - 2, Math.floor(x)), f = x - i0, i1 = i0 + 1;
    for (let b = 0; b < NB; b++) { qa.fromArray(e.quat, (i0 * NB + b) * 4); qb.fromArray(e.quat, (i1 * NB + b) * 4); bones[b].quaternion.slerpQuaternions(qa, qb, f); }
    bones[0].position.set(e.root[i0 * 3] + (e.root[i1 * 3] - e.root[i0 * 3]) * f, e.root[i0 * 3 + 1] + (e.root[i1 * 3 + 1] - e.root[i0 * 3 + 1]) * f, e.root[i0 * 3 + 2] + (e.root[i1 * 3 + 2] - e.root[i0 * 3 + 2]) * f);
    const M = dynMeshes.length;
    for (let k = 0; k < M; k++) {
      const m = dynMeshes[k], a = (i0 * M + k) * 10, b = (i1 * M + k) * 10, d = e.dyn;
      m.position.set(d[a] + (d[b] - d[a]) * f, d[a + 1] + (d[b + 1] - d[a + 1]) * f, d[a + 2] + (d[b + 2] - d[a + 2]) * f);
      qa.fromArray(d, a + 3); qb.fromArray(d, b + 3); m.quaternion.slerpQuaternions(qa, qb, f);
      if (!m.userData.box) m.scale.set(d[a + 7] + (d[b + 7] - d[a + 7]) * f, d[a + 8] + (d[b + 8] - d[a + 8]) * f, d[a + 9] + (d[b + 9] - d[a + 9]) * f);
    }
  }
  // rep cycle: hold, lift, squeeze, lower (seconds)
  const CYC = [0.35, 1.15, 0.35, 1.9], TOT = CYC[0] + CYC[1] + CYC[2] + CYC[3];
  function sAt(t) {
    t = ((t % TOT) + TOT) % TOT;
    if (t < CYC[0]) return 0; t -= CYC[0];
    if (t < CYC[1]) return 0.5 - 0.5 * Math.cos(Math.PI * t / CYC[1]); t -= CYC[1];
    if (t < CYC[2]) return 1; t -= CYC[2];
    return 0.5 + 0.5 * Math.cos(Math.PI * t / CYC[3]);
  }
  function frame(now) {
    raf = 0; if (!running) return;
    const dt = Math.min(0.05, (now - lastT) / 1000 || 0); lastT = now;
    if (!paused) clock += dt * speed;
    fit();
    if (mode === 'ex' && ex) pose(phase != null ? phase : sAt(clock));
    if (mode === 'heat' && spin) { body.rotation.y += dt * spin; }
    controls.update(); lights(); renderer.render(scene, camera);
    raf = requestAnimationFrame(frame);
  }
  function start() { if (!running) { running = true; lastT = performance.now(); raf = requestAnimationFrame(frame); } }
  function stop() { running = false; if (raf) cancelAnimationFrame(raf); raf = 0; }
  function clearMachine() { for (const m of [...machine.children]) { machine.remove(m); if (m.userData.box) m.geometry.dispose(); } dynMeshes = []; }

  const api = {
    muscles: J.muscles, renderer, canvas,
    async load(id) {
      const e = await fetchEx(id); mode = 'ex'; body.rotation.y = 0; clearMachine(); ex = e;
      for (const p of e.meta.static) { const m = mk(p, p.x); place(m, p.x); if (m.userData.box) { } machine.add(m); }
      e.meta.dyn.forEach((p, k) => { const x = Array.from(e.dyn.subarray(k * 10, k * 10 + 10)); const m = mk(p, x); machine.add(m); dynMeshes.push(m); });
      highlight(e.meta.mus[0], e.meta.mus[1]); camDef = e.meta.cam; bbox = e.meta.box; fitPts = e.meta.pts; fit(); api.view('default'); clock = 0; fit(); pose(0);
      return e.meta;
    },
    view(name) {
      if (mode === 'heat') { const a = { front: 0, back: 180, side: 90 }[name] ?? 0; setCam(a, 6, 5.6, [0, 0.9, 0]); return; }
      const c = camDef; if (!c) return;
      const az0 = c[0]; // old convention: angle from +x(forward) toward +y(left) -> here from forward(z) toward left(x)
      const az = { default: az0, side: az0 >= 0 ? 90 : -90, front: 0, back: 180, quarter: az0 >= 0 ? 40 : -40 }[name] ?? az0;
      setCam(az, name === 'default' ? c[1] : 10, c[2], c[3]);
    },
    showHeat(levels, opts = {}) { mode = 'heat'; fitPts = null; bbox = [[-0.75, 0, -0.3], [0.75, 1.78, 0.3]]; clearMachine(); ex = null; camDef = null; for (const b of bones) b.quaternion.identity(); bones[0].position.set(restRoot[0], restRoot[1], restRoot[2]); heat(levels); spin = opts.spin || 0; body.rotation.y = opts.rot || 0; setCam(0, 6, 5.6, [0, 0.9, 0]); fit(); },
    setHeat: heat,
    setSpeed(v) { speed = v; }, setPaused(v) { paused = v; }, isPaused: () => paused, setPhase(v) { phase = v; },
    start, stop, renderOnce() { fit(); if (mode === 'ex' && ex) pose(phase != null ? phase : sAt(clock)); controls.update(); lights(); renderer.render(scene, camera); },
    prefetch: fetchEx,
  };
  return api;
}
