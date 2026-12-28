// El kraken en 3D: tentáculos con el mismo trazo del logo (contorno negro) en solo dos verdes apagados de la app.
// Cada tentáculo es una curva que se integra paso a paso: la curvatura decide cuánto se enrolla.
import {
  BackSide, BufferAttribute, BufferGeometry, Color, DynamicDrawUsage, Group, InstancedMesh, Matrix4, Mesh,
  MeshBasicMaterial, PerspectiveCamera, PlaneGeometry, Scene, ShaderMaterial, Shape, ExtrudeGeometry,
  SRGBColorSpace, TextureLoader, TorusGeometry, CircleGeometry, Vector3, WebGLRenderer,
} from 'three';

const SEG = 72, RAD = 14, SUCK = 22;
const INK = new Color('#050505');
const lerp = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, t) => { t = Math.min(1, Math.max(0, (t - a) / (b - a))); return t * t * (3 - 2 * t); };

const vert = `attribute float aT; varying vec3 vN; varying vec3 vV; varying float vT; varying float vA; attribute float aA; uniform float uOut;
void main(){ vT=aT; vA=aA; vec3 p=position+normal*uOut; vec4 m=modelViewMatrix*vec4(p,1.); vN=normalize(normalMatrix*normal); vV=normalize(-m.xyz); gl_Position=projectionMatrix*m; }`;
const frag = `varying vec3 vN; varying vec3 vV; varying float vT; varying float vA;
// Dos tonos planos: esmeralda 700 (piel) y esmeralda 900 (vientre)
void main(){ gl_FragColor=vec4(mix(vec3(.016,.471,.341),vec3(.024,.306,.231),smoothstep(.36,.39,cos(vA))),1.); }`;

class Tentacle {
  constructor(o) {
    this.o = o; this.g = new Group();
    const n = (SEG + 1) * (RAD + 1);
    this.pos = new Float32Array(n * 3); this.nor = new Float32Array(n * 3);
    const t = new Float32Array(n), a = new Float32Array(n), idx = [];
    for (let i = 0, k = 0; i <= SEG; i++) for (let j = 0; j <= RAD; j++, k++) {
      t[k] = i / SEG; a[k] = (j / RAD) * Math.PI * 2;
      if (i < SEG && j < RAD) { const p = k, q = k + RAD + 1; idx.push(p, p + 1, q, q, p + 1, q + 1); }
    }
    const geo = this.geo = new BufferGeometry();
    geo.setAttribute('position', new BufferAttribute(this.pos, 3).setUsage(DynamicDrawUsage));
    geo.setAttribute('normal', new BufferAttribute(this.nor, 3).setUsage(DynamicDrawUsage));
    geo.setAttribute('aT', new BufferAttribute(t, 1)); geo.setAttribute('aA', new BufferAttribute(a, 1)); geo.setIndex(idx);
    const skin = new ShaderMaterial({ vertexShader: vert, fragmentShader: frag, uniforms: { uOut: { value: 0 } } });
    const line = new ShaderMaterial({ vertexShader: vert, fragmentShader: `void main(){gl_FragColor=vec4(.02,.02,.02,1.);}`, uniforms: { uOut: { value: .045 } }, side: BackSide });
    const body = new Mesh(geo, skin), out = new Mesh(geo, line);
    const ring = new InstancedMesh(Tentacle.ring, Tentacle.lime, SUCK);
    const hole = new InstancedMesh(Tentacle.hole, Tentacle.dark, SUCK);
    const edge = new InstancedMesh(Tentacle.edge, Tentacle.ink, SUCK);
    this.ins = [ring, hole, edge];
    [body, out, ring, hole, edge].forEach((m) => { m.frustumCulled = false; this.g.add(m); });
    this.p = new Vector3(); this.d = new Vector3(); this.b = new Vector3(); this.m = new Matrix4(); this.s = new Vector3(); this.q = new Vector3();
  }
  // grow: 0 escondido, 1 completo · grip: 0 suelto, 1 agarrando
  update(time, grow, grip) {
    const { o, p, d, b, m, s, q } = this;
    const len = o.len * grow, ds = len / SEG;
    p.set(...o.at);
    let th = o.dir; const cz = o.z || 0;
    const kEnd = lerp(o.loose, o.curl, grip), kMid = lerp(o.bend * .4, o.bend, grip);
    let si = 0, gap = 0;
    for (let i = 0, k = 0; i <= SEG; i++) {
      const t = i / SEG;
      const wave = Math.sin(time * o.sp + o.ph - t * 5) * .16 + Math.sin(time * o.sp * .6 + o.ph * 2 - t * 9) * .08;
      const curv = kMid * smooth(.05, .5, t) + kEnd * smooth(.5, 1, t) * (0.6 + 2.2 * t * t) + wave * (1 - grip * .45);
      th += curv * ds;
      const lean = (o.lean || 0) * Math.cos(t * Math.PI * (o.leanF || 1)) ;
      d.set(Math.cos(th), Math.sin(th), lean).normalize();
      if (i) p.addScaledVector(d, ds);
      // vientre: hacia el lado al que se enrolla, girado un poco hacia la cámara
      const side = Math.sign(o.curl);
      b.set(-Math.sin(th) * side, Math.cos(th) * side, .75).addScaledVector(d, -(-Math.sin(th) * side * d.x + Math.cos(th) * side * d.y + .75 * d.z)).normalize();
      s.crossVectors(d, b).normalize();
      const r = o.r * (Math.pow(1 - t, .8) * .985 + .015) * Math.min(1, grow * 1.4);
      for (let j = 0; j <= RAD; j++, k++) {
        const a = (j / RAD) * Math.PI * 2, c = Math.cos(a), sn = Math.sin(a), f = c > .5 ? .86 : 1;
        const nx = b.x * c + s.x * sn, ny = b.y * c + s.y * sn, nz = b.z * c + s.z * sn, h = k * 3;
        this.nor[h] = nx; this.nor[h + 1] = ny; this.nor[h + 2] = nz;
        this.pos[h] = p.x + nx * r * f; this.pos[h + 1] = p.y + ny * r * f; this.pos[h + 2] = p.z + nz * r * f + cz;
      }
      gap += ds;
      if (si < SUCK && r > .02 && gap > r * 1.42) {
        gap = 0; const sc = r * .6 * (.97 + .03 * Math.sin(time * 2 + si)), off = r * .74;
        q.copy(p).addScaledVector(b, off); q.z += cz;
        m.makeBasis(s, d, b).setPosition(q); m.scale(this._v(sc, sc * .92, sc));
        this.ins.forEach((x) => x.setMatrixAt(si, m)); si++;
      }
    }
    this.geo.attributes.position.needsUpdate = this.geo.attributes.normal.needsUpdate = true;
    this.ins.forEach((x) => { x.count = si; x.instanceMatrix.needsUpdate = true; });
  }
  _v(x, y, z) { return (this.__v ||= new Vector3()).set(x, y, z); }
}
Tentacle.ring = new TorusGeometry(.7, .32, 10, 26);
Tentacle.edge = new TorusGeometry(.72, .42, 6, 26); Tentacle.edge.translate(0, 0, -.16);
Tentacle.hole = new CircleGeometry(.62, 20); Tentacle.hole.translate(0, 0, .06);
Tentacle.lime = new MeshBasicMaterial({ color: '#047857' });
Tentacle.dark = new MeshBasicMaterial({ color: '#064e3b' });
Tentacle.ink = new MeshBasicMaterial({ color: INK });

function slab(url) {
  const g = new Group(), w = 4.8, h = 3, r = .16, sh = new Shape();
  sh.moveTo(-w / 2 + r, -h / 2); sh.lineTo(w / 2 - r, -h / 2); sh.quadraticCurveTo(w / 2, -h / 2, w / 2, -h / 2 + r);
  sh.lineTo(w / 2, h / 2 - r); sh.quadraticCurveTo(w / 2, h / 2, w / 2 - r, h / 2); sh.lineTo(-w / 2 + r, h / 2);
  sh.quadraticCurveTo(-w / 2, h / 2, -w / 2, h / 2 - r); sh.lineTo(-w / 2, -h / 2 + r); sh.quadraticCurveTo(-w / 2, -h / 2, -w / 2 + r, -h / 2);
  const box = new ExtrudeGeometry(sh, { depth: .16, bevelEnabled: false }); box.translate(0, 0, -.16);
  g.add(new Mesh(box, [new MeshBasicMaterial({ color: '#18181b' }), new MeshBasicMaterial({ color: '#3f3f46' })]));
  const map = new TextureLoader().load(url); map.colorSpace = SRGBColorSpace; map.anisotropy = 8;
  const scr = new Mesh(new PlaneGeometry(w - .22, (w - .22) * .625), new MeshBasicMaterial({ map })); scr.position.z = .012; g.add(scr);
  return g;
}

// Cada fila es un brazo. at: de dónde sale · dir: hacia dónde · curl: cuánto se enrolla la punta
const ARMS = [
  { at: [-3.3, -4.6, 0], dir: 1.76, len: 7.9, r: .5, bend: -.10, curl: -1.15, loose: .35, sp: .8, ph: 0, z: -.75, lean: .22 },
  { at: [3.5, -4.7, 0], dir: 1.4, len: 8.4, r: .54, bend: .10, curl: 1.15, loose: -.4, sp: .7, ph: 2, z: -.8, lean: .24 },
  { at: [-1.5, -4.8, 0], dir: 2.35, len: 5.9, r: .42, bend: -.34, curl: -1.7, loose: .5, sp: .9, ph: 4, z: .75 },
  { at: [1.9, -4.8, 0], dir: .85, len: 5.7, r: .42, bend: .34, curl: 1.75, loose: -.5, sp: 1, ph: 1, z: .8 },
  { at: [0, -4.9, 0], dir: 1.75, len: 3.9, r: .4, bend: .05, curl: 1.9, loose: -1, sp: 1.1, ph: 3, z: 1.1 },
  { at: [3.1, -4.9, 0], dir: 1.9, len: 4.1, r: .36, bend: -.08, curl: -1.9, loose: .9, sp: .9, ph: 5, z: 1.5 },
  { at: [6, -4.9, 0], dir: 1.35, len: 7, r: .5, bend: -.1, curl: -1.5, loose: .6, sp: .65, ph: 6, z: -1.7 },
  { at: [.7, -4.9, 0], dir: 1.5, len: 9.8, r: .5, bend: .02, curl: -1.0, loose: .4, sp: .55, ph: 7, z: -1.3 },
];

export function createKraken(canvas, { screen = null, small = false } = {}) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.5 : 1.75));
  const scene = new Scene(), cam = new PerspectiveCamera(32, 1, .1, 60), rig = new Group(); scene.add(rig);
  // En el cierre no hay pantalla que sujetar: el brazo central se agacha para no tapar el texto
  const arms = (screen ? ARMS : ARMS.map((o, i) => (i === 7 ? { ...o, len: 3.6, at: [1.6, -4.9, 0] } : o))).map((o) => { const t = new Tentacle(o); rig.add(t.g); return t; });
  const pad = screen ? slab(screen) : null; if (pad) rig.add(pad);
  const st = { grow: 0, grip: screen ? 1 : .55, out: 0, mx: 0, my: 0, x: 0, y: 0 };
  let W = 0, H = 0, raf = 0, on = false, t0 = performance.now(), time = 0;
  function resize() {
    W = canvas.clientWidth; H = canvas.clientHeight; if (!W || !H) return;
    renderer.setSize(W, H, false); cam.aspect = W / H; cam.updateProjectionMatrix(); draw();
  }
  function draw() {
    const tall = cam.aspect < .9;
    if (screen) {
      cam.position.set(0, 0, tall ? 19.5 : 14.5); rig.position.set(tall ? 0 : 2.75 * Math.min(1, cam.aspect / 1.5), tall ? -2.3 : -.95, 0); rig.scale.setScalar(tall ? Math.min(1, cam.aspect * 1.75) : Math.min(1, cam.aspect / 1.55));
    } else { cam.position.set(0, 0, tall ? 22 : 13); rig.position.set(0, tall ? -1.6 : .35, 0); }
    st.x += (st.mx - st.x) * .06; st.y += (st.my - st.y) * .06;
    rig.rotation.set(st.y * .07 * (1 - st.out), st.x * .12 * (1 - st.out), 0);
    if (pad) {
      const e = st.out, k = rig.scale.x, front = cam.position.z - rig.position.z, fit = (2 * Math.tan((cam.fov * Math.PI) / 360));
      // Al bajar, la pantalla se acerca hasta llenar la ventana
      const zEnd = front - (Math.min(4.58 / cam.aspect, 2.86) * .99 * k) / fit;
      const zz = lerp(0, tall ? 6 : Math.max(0, zEnd) / k, e);
      pad.position.set(lerp(0, -rig.position.x / k, e), lerp(Math.sin(time * .8) * .05, -rig.position.y / k, e), zz);
      pad.rotation.set(lerp(-.05, 0, e), lerp(-.2 + Math.sin(time * .5) * .03, 0, e), lerp(.035, 0, e));
    }
    arms.forEach((a, i) => { const g = Math.min(1, Math.max(0, st.grow * 1.6 - i * .085)); a.g.position.y = -st.out * 7; a.g.visible = g > .01; if (g > .01) a.update(time, g * g * (3 - 2 * g), st.grip * (1 - st.out)); });
    renderer.render(scene, cam);
  }
  function loop(n) { raf = requestAnimationFrame(loop); time += Math.min(.05, (n - t0) / 1000); t0 = n; draw(); }
  addEventListener('resize', resize); resize();
  return {
    state: st, draw, resize,
    at(t) { time = t; draw(); },
    play() { if (!on) { on = true; t0 = performance.now(); raf = requestAnimationFrame(loop); } },
    stop() { on = false; cancelAnimationFrame(raf); },
  };
}
