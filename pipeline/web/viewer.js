import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

const D2R = Math.PI / 180;
// ink drawing style: white fills, black outlines drawn in a screen-space pass, muscle grooves inked on the body.
// Worked muscles are filled red only when the Muscles setting is on.
const HAIR = 0x0c0c0e, PAPER = 0xffffff, INK = 0x0c0c0e;
const lin = (c) => c.map(v => Math.pow(v, 2.2));   // colours below are written as they look on screen
const SKIN = [1, 1, 1], EYE = lin([0.1, 0.1, 0.1]);
const PRIM = lin([0.88, 0.22, 0.17]), SEC = lin([0.97, 0.66, 0.58]);
const HEAT = [SKIN, lin([0.78, 0.87, 0.99]), lin([0.45, 0.66, 0.98]), lin([0.20, 0.42, 0.93]), lin([0.08, 0.20, 0.70])];
const MATS = {
  frame: { color: 0xffffff }, pad: { color: 0x47474b }, plate: { color: 0x2c2c30 }, steel: { color: 0xe4e4e8 },
  cable: { color: 0x0c0c0e }, accent: { color: 0xffffff },
};
const POST_VS = 'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}';
const POST_FS = `
#include <packing>
uniform sampler2D tColor,tNormal,tDepth; uniform vec2 px; uniform float near,far,thick,cssPx,hatchK,toneK; uniform vec3 ink,lightV; varying vec2 vUv;
float vz(vec2 uv){return -perspectiveDepthToViewZ(texture2D(tDepth,uv).x,near,far);}
vec3 nr(vec2 uv){return texture2D(tNormal,uv).xyz*2.-1.;}
float hash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
float dEdge(vec2 uv,vec2 o){   // outline where depth jumps. Second difference: flat tilted surfaces give 0
  float zc=vz(uv); float dd=(abs(vz(uv-o)+vz(uv+o)-2.*zc)+abs(vz(uv+vec2(-o.x,o.y))+vz(uv+vec2(o.x,-o.y))-2.*zc))/zc;
  return smoothstep(.0025,.006,dd);
}
float nEdge(vec2 uv,vec2 o){   // inner line where the surface turns sharply
  float nd=2.-dot(nr(uv-o),nr(uv+o))-dot(nr(uv+vec2(-o.x,o.y)),nr(uv+vec2(o.x,-o.y)));
  float body=1.-step(.5,texture2D(tColor,uv).a);   // body pixels carry alpha 0
  return smoothstep(mix(NLO,BLO,body),mix(NHI,BHI,body),nd);
}
void main(){
  vec2 P=vUv/px/cssPx;                                                   // position in screen pixels
  vec2 uv=vUv+(vec2(vn(P/34.),vn(P/34.+31.7))-.5)*px*cssPx*1.7;          // slow hand wobble
  vec3 n=nr(uv); float shade=clamp(.5-.5*dot(n,lightV),0.,1.);           // 0 facing the light, 1 facing away
  float wv=(.62+.8*vn(P/64.+9.))*mix(.7,1.5,shade);                      // pen pressure: varies along the stroke, heavier on the shadow side
  vec4 col=texture2D(tColor,uv); float e=0.;
  for(int i=0;i<TAPS;i++){vec2 j=TAPS==1?vec2(0.):(vec2(float(i/2),float(i-2*(i/2)))-.5)*px*.9;
    e+=max(dEdge(uv+j,px*thick*wv),nEdge(uv+j,px*thick*wv*.62));}
  e/=float(TAPS);
  float obj=1.-step(.99999,texture2D(tDepth,uv).x), dark=smoothstep(.66,.92,shade)*obj*hatchK;   // hatching in the deep shadow only
  vec2 hp=P+(vec2(vn(P/50.+3.),vn(P/50.+47.))-.5)*5.; float c=(hp.x+hp.y)/5.2, ln=abs(fract(c)-.5)*2.;
  float hatch=(1.-smoothstep(dark*.34,dark*.34+.3,ln))*step(.02,dark)*smoothstep(.28,.42,vn(vec2((hp.x-hp.y)/22.,floor(c)*7.3)));
  vec2 ho=px*thick*1.3; float hin=1.;   // inside dark fills (hair, pads, plates) the edges are drawn light instead of dark
  for(int i=0;i<4;i++){vec2 q=uv+ho*vec2(i<2?1.:-1.,(i==0||i==2)?1.:-1.); vec4 a=texture2D(tColor,q); hin*=(1.-step(.42,max(a.r,max(a.g,a.b))))*step(.25,a.a);}
  float zc=vz(uv), cav=0.;                                               // cavity shade: darker where nearby surfaces sit in front (contact, folds)
  for(int i=0;i<8;i++){float an=float(i)*.7854+vn(P/3.)*.8; vec2 q=uv+vec2(cos(an),sin(an))*px*cssPx*(i<4?5.:11.); float dz=zc-vz(q); cav+=smoothstep(.004,.03,dz)*(1.-smoothstep(.10,.22,dz));}
  cav=min(cav/8.*1.6,1.);
  float isDark=(1.-step(.42,max(col.r,max(col.g,col.b))))*step(.25,col.a);
  float tone=1.-obj*toneK*(.13*smoothstep(.40,.62,shade)+.12*smoothstep(.72,.90,shade)+.20*cav);          // soft grey wash, two steps plus cavities
  vec3 fill=col.rgb*mix(tone,1.,isDark)+isDark*obj*toneK*mix(.03,.16,step(.75,col.a))*(1.-smoothstep(.25,.6,shade));               // dark fills get a light side instead
  vec3 outc=mix(fill,ink,max(e,hatch*.7)); outc=mix(outc,vec3(mix(.36,.80,step(.75,col.a))),e*hin*.9);
  // Use the drawn strokes on locks instead of tracing every overlap.
  if(abs(col.a-.5)<.01 && isDark>.5) outc=col.rgb+vec3(.012*(1.-shade)+.012*e*hin);
  gl_FragColor=vec4(outc,1.);
  #include <colorspace_fragment>
}`;
const smooth = (t) => t * t * (3 - 2 * t);
const VAL0 = 1.0, VAL1 = 1;   // muscle lines: width relative to the outline, and ink strength

export async function createViewer(canvas, base = './') {
  const [J, B] = await Promise.all([fetch(base + 'char.json').then(r => r.json()), fetch(base + 'char.bin').then(r => r.arrayBuffer())]);
  const view = (n, T) => { const [o, l] = J.views[n]; return new T(B.slice(o, o + l)); };
  const pos = view('pos', Float32Array), idx = view('idx', Uint16Array), mus = view('muscle', Uint8Array), sh = view('shorts', Uint8Array), eye = view('eye', Uint8Array);
  const nv = pos.length / 3, NM = J.muscles.length, NB = J.bones.length;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const scene = new THREE.Scene(); scene.background = new THREE.Color(PAPER);
  const ramp = new THREE.DataTexture(new Uint8Array(10).fill(255), 10, 1, THREE.RedFormat); ramp.minFilter = ramp.magFilter = THREE.NearestFilter; ramp.needsUpdate = true;
  const key = new THREE.DirectionalLight(0xffffff, Math.PI); key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -0.0005; key.shadow.normalBias = 0.02; key.shadow.radius = 5;
  Object.assign(key.shadow.camera, { left: -2.2, right: 2.2, top: 2.6, bottom: -1.2, near: 0.5, far: 12 }); scene.add(key, key.target);
  const floor = new THREE.Mesh(new THREE.CircleGeometry(4, 48), new THREE.ShadowMaterial({ opacity: 0.07 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
  // outline pass: colour target + view normals and depth, then edges are inked on a full-screen quad
  const dpr = renderer.getPixelRatio(), SS = dpr >= 2 ? 1 : 2;
  const colorRT = new THREE.WebGLRenderTarget(4, 4, { samples: 4 }); colorRT.texture.colorSpace = THREE.SRGBColorSpace;
  const normRT = new THREE.WebGLRenderTarget(4, 4, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); normRT.depthTexture = new THREE.DepthTexture(4, 4);
  const normMat = new THREE.MeshNormalMaterial();
  const post = new THREE.ShaderMaterial({ vertexShader: POST_VS, fragmentShader: POST_FS, depthTest: false, depthWrite: false, defines: { TAPS: SS === 2 ? 4 : 1, NLO: '0.5', NHI: '1.0', BLO: '0.4', BHI: '0.8' },
    uniforms: { tColor: { value: colorRT.texture }, tNormal: { value: normRT.texture }, tDepth: { value: normRT.depthTexture }, px: { value: new THREE.Vector2() }, near: { value: 0.1 }, far: { value: 60 }, thick: { value: 1 }, cssPx: { value: 1 }, hatchK: { value: 1 }, toneK: { value: 1 }, lightV: { value: new THREE.Vector3(0, 0, 1) }, ink: { value: new THREE.Color(INK) } } });
  const postScene = new THREE.Scene(), postCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); postScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), post));
  const bsz = new THREE.Vector2();
  function draw() {
    renderer.getDrawingBufferSize(bsz); const w = Math.max(4, bsz.x * SS), h = Math.max(4, bsz.y * SS);
    if (colorRT.width !== w || colorRT.height !== h) { colorRT.setSize(w, h); normRT.setSize(w, h); }
    post.uniforms.px.value.set(1 / w, 1 / h); post.uniforms.thick.value = Math.max(1, dpr * SS * 0.95); post.uniforms.cssPx.value = dpr * SS; post.uniforms.lightV.value.subVectors(key.position, key.target.position).normalize().transformDirection(camera.matrixWorldInverse); lineW.value = Math.max(1, dpr * SS * 1.1); post.uniforms.near.value = camera.near; post.uniforms.far.value = camera.far;
    floor.visible = true; renderer.shadowMap.autoUpdate = true; renderer.setRenderTarget(colorRT); renderer.render(scene, camera);
    const bg = scene.background; floor.visible = false; scene.background = null; scene.overrideMaterial = normMat; renderer.shadowMap.autoUpdate = false; renderer.setClearColor(0x8080ff, 1);
    renderer.setRenderTarget(normRT); renderer.render(scene, camera);
    scene.overrideMaterial = null; scene.background = bg; floor.visible = true;
    renderer.setRenderTarget(null); renderer.render(postScene, postCam);
  }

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
  // per-vertex data for the drawn look: hl = primary/secondary weight, misc = shorts/eye flag,
  // grp = muscle weights packed into 4 channels so neighbouring muscles land in different channels (their borders get an ink line)
  const GRP = { chest: 0, front_delt: 1, side_delt: 2, rear_delt: 1, biceps: 3, triceps: 0, forearms: 1, abs: 1, obliques: 2, lats: 3, upper_back: 0, traps: 3, lower_back: 1, glutes: 0, quads: 1, hamstrings: 2, adductors: 3, calves: 0 };
  const gi = J.muscles.map(m => GRP[m] ?? 0);
  const hl = new Float32Array(nv * 2), misc = new Float32Array(nv * 2), grp = new Float32Array(nv * 4);
  for (let i = 0; i < nv; i++) { misc[i * 2] = sh[i] ? 1 : 0; misc[i * 2 + 1] = eye[i] / 255; for (let k = 0; k < NM; k++) { const w = Math.min(1, mus[i * NM + k] / 200), o = i * 4 + gi[k]; if (w > grp[o]) grp[o] = w; } }
  geo.setAttribute('hl', new THREE.BufferAttribute(hl, 2)); geo.setAttribute('misc', new THREE.BufferAttribute(misc, 2)); geo.setAttribute('grp', new THREE.BufferAttribute(grp, 4));
  { const L = J.views.lines ? view('lines', Float32Array) : new Float32Array(nv * 8), la = new Float32Array(nv * 4), lb = new Float32Array(nv * 4);   // drawn muscle lines: 4 x (field, weight)
    for (let i = 0; i < nv; i++) for (let k = 0; k < 4; k++) { la[i * 4 + k] = L[i * 8 + k]; lb[i * 4 + k] = L[i * 8 + 4 + k]; }
    geo.setAttribute('lnA', new THREE.BufferAttribute(la, 4)); geo.setAttribute('lnB', new THREE.BufferAttribute(lb, 4)); }
  const bodyMat = new THREE.MeshToonMaterial({ vertexColors: true, gradientMap: ramp });
  const lineW = { value: 1 }, uMus = { value: 0 }, uHeat = { value: 0 }, uVal = { value: new THREE.Vector2(VAL0, VAL1) };
  bodyMat.onBeforeCompile = (s) => {   // fills and lines are thresholded per pixel, so they stay crisp
    const C = (c) => ({ value: new THREE.Color().fromArray(c) });
    Object.assign(s.uniforms, { cPrim: C(PRIM), cSec: C(SEC), cSkin: C(SKIN), cInk: { value: new THREE.Color(INK) }, lineW, uMus, uHeat, uVal });
    s.vertexShader = 'attribute vec2 hl;attribute vec2 misc;attribute vec4 grp;attribute vec4 lnA;attribute vec4 lnB;varying vec2 vHl;varying vec2 vMisc;varying vec4 vGrp;varying vec4 vLa;varying vec4 vLb;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvHl=hl;vMisc=misc;vGrp=grp;vLa=lnA;vLb=lnB;');
    s.fragmentShader = 'varying vec2 vHl;varying vec2 vMisc;varying vec4 vGrp;varying vec4 vLa;varying vec4 vLb;uniform vec3 cPrim,cSec,cSkin,cInk;uniform float lineW,uMus,uHeat;uniform vec2 uVal;float mLine=0.;\n' + s.fragmentShader
      .replace('#include <color_fragment>', `#include <color_fragment>
        vec4 gw=fwidth(vGrp)+1e-4; vec4 gk=smoothstep(.5-gw,.5+gw,vGrp); float inside=max(max(gk.x,gk.y),max(gk.z,gk.w));
        vec2 hw=fwidth(vHl)+1e-4; vec2 hk=smoothstep(.5-hw,.5+hw,vHl)*uMus;
        float sw=fwidth(vMisc.x)+1e-4; float sk=smoothstep(.5-sw,.5+sw,vMisc.x);
        vec3 base=mix(cSkin,diffuseColor.rgb,max(inside*uHeat,step(.5,vMisc.y)));
        diffuseColor.rgb=mix(mix(mix(base,cSec,hk.y),cPrim,hk.x),cSkin,sk*(1.-uHeat*inside));
        vec4 lf=vec4(vLa.x,vLa.z,vLb.x,vLb.z), lw=vec4(vLa.y,vLa.w,vLb.y,vLb.w);   // muscle lines: ink near each field's zero, thinner toward the ends
        vec4 ld=abs(lf)/(fwidth(lf)+1e-6), wd=max(vec4(1e-3),lineW*uVal.x*(.15+1.25*pow(lw,vec4(1.6))));   // brush stroke: full in the middle, pointed at the ends
        vec4 lk=(1.-smoothstep(wd*.45,wd,ld))*step(.03,lw); float ml=max(max(lk.x,lk.y),max(lk.z,lk.w))*(1.-sk)*uVal.y;
        mLine=max(ml, 1.-smoothstep(lineW*.5,lineW,abs(vMisc.x-.5)/sw));`)
      .replace('#include <dithering_fragment>', '#include <dithering_fragment>\ngl_FragColor.rgb=mix(gl_FragColor.rgb,cInk,mLine);gl_FragColor.a=0.;');
  };
  const body = new THREE.SkinnedMesh(geo, bodyMat); body.add(bones[0]); body.bind(new THREE.Skeleton(bones, inv), new THREE.Matrix4());
  body.castShadow = true; body.frustumCulled = false; scene.add(body);
  const restRoot = J.head[0];
  if (J.views.hairPos) {   // hair rides on the head bone
    const hb = J.bones.indexOf('head'), hp = view('hairPos', Float32Array), o = J.head[hb];
    for (let i = 0; i < hp.length; i += 3) { hp[i] -= o[0]; hp[i + 1] -= o[1]; hp[i + 2] -= o[2]; }
    let hg = new THREE.BufferGeometry(); hg.setAttribute('position', new THREE.BufferAttribute(hp, 3)); hg.setIndex(new THREE.BufferAttribute(view('hairIdx', Uint16Array), 1));
    hg.computeVertexNormals();
    hg.setAttribute('strand', new THREE.BufferAttribute(view('hairStrand', Uint8Array), 1, true));
    const hm = new THREE.MeshBasicMaterial({ color: HAIR, side: THREE.DoubleSide });
    hm.onBeforeCompile = (s) => {
      s.vertexShader = 'attribute float strand; varying float vStrand;\n' + s.vertexShader
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvStrand = strand;');
      s.fragmentShader = 'varying float vStrand;\n' + s.fragmentShader
        .replace('#include <dithering_fragment>', `#include <dithering_fragment>
          gl_FragColor.rgb += vec3(.44*smoothstep(.76, .99, vStrand));
          gl_FragColor.a = .5;`); // hair marker for the ink pass
    };
    const hair = new THREE.Mesh(hg, hm); hair.castShadow = true; hair.frustumCulled = false; bones[hb].add(hair);
  }

  function paint(fn) {
    for (let i = 0; i < nv; i++) {
      let c = eye[i] ? EYE : fn(i);
      col[i * 3] = c[0]; col[i * 3 + 1] = c[1]; col[i * 3 + 2] = c[2];
    }
    geo.attributes.color.needsUpdate = true;
  }
  const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
  function highlight(prim, sec) {
    const pi = (prim || []).map(m => J.muscles.indexOf(m)).filter(i => i >= 0), sj = (sec || []).map(m => J.muscles.indexOf(m)).filter(i => i >= 0);
    paint(() => SKIN); uHeat.value = 0;
    for (let i = 0; i < nv; i++) {
      let a = 0, b = 0; for (const k of pi) a = Math.max(a, mus[i * NM + k]); for (const k of sj) b = Math.max(b, mus[i * NM + k]);
      hl[i * 2] = Math.min(1, a / 200); hl[i * 2 + 1] = Math.min(1, b / 200);
    }
    geo.attributes.hl.needsUpdate = true;
  }
  function heat(levels) { // {muscle: 0..1}
    hl.fill(0); geo.attributes.hl.needsUpdate = true; uHeat.value = 1;
    const lv = J.muscles.map(m => Math.max(0, Math.min(1, levels[m] || 0)));
    paint((i) => {
      let best = 0, w = 0; for (let k = 0; k < NM; k++) { const m = mus[i * NM + k]; if (m > w) { w = m; best = lv[k]; } }
      if (w <= 0 || best <= 0) return HEAT[0];
      const x = 1 + best * (HEAT.length - 2), i0 = Math.min(HEAT.length - 2, Math.floor(x));
      return mix(HEAT[i0], HEAT[i0 + 1], x - i0);
    });
  }

  // machine
  const mats = {}; for (const k in MATS) mats[k] = new THREE.MeshToonMaterial({ color: MATS[k].color, gradientMap: ramp });
  const cylGeo = new THREE.CylinderGeometry(1, 1, 1, 28), sphGeo = new THREE.SphereGeometry(1, 24, 16);
  const PP = [[0, .5], [.07, .5], [.07, .56], [.17, .56], [.2, .44], [.24, .3], [.5, .3], [.52, .36], [.56, .36], [.58, .3], [.8, .3], [.85, .5], [.965, .5], [1, .38]];   // plate: bore collar, hub, recess with a raised ring, rim
  const plateGeo = new THREE.LatheGeometry([...PP, ...PP.slice().reverse().map(([r, y]) => [r, -y])].map(([r, y]) => new THREE.Vector2(r, y)), 44);
  const machine = new THREE.Group(); scene.add(machine);
  function mk(p, x) {
    let m;
    if (p.k === 'box') { const r = Math.min(x[7], x[8], x[9]) * Math.min(0.5, Math.max(0.06, p.b * 0.5)); m = new THREE.Mesh(new RoundedBoxGeometry(x[7], x[8], x[9], 3, r), mats[p.m]); m.userData.box = 1; }
    else m = new THREE.Mesh(p.k === 'cyl' ? (p.m === 'plate' && x[8] < x[7] * 0.8 ? plateGeo : cylGeo) : sphGeo, mats[p.m]);
    m.castShadow = true; return m;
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
    L(key, 0.75, 0.9, 5);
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
    controls.update(); lights(); draw();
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
    setHeat: heat, setHatch(k) { post.uniforms.hatchK.value = k; }, setTone(k) { post.uniforms.toneK.value = k; }, setBox(lo, hi) { bbox = [lo, hi]; fitPts = null; setCam(curAz, curEl, 5.6, [0, 0.9, 0]); }, setMuscles(on) { uMus.value = on ? 1 : 0; }, setValley(a, b) { uVal.value.set(a, b); },
    setSpeed(v) { speed = v; }, setPaused(v) { paused = v; }, isPaused: () => paused, setPhase(v) { phase = v; },
    start, stop, renderOnce() { fit(); if (mode === 'ex' && ex) pose(phase != null ? phase : sAt(clock)); controls.update(); lights(); draw(); },
    prefetch: fetchEx,
  };
  return api;
}
