import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

gsap.registerPlugin(ScrollTrigger);
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const base = document.body.dataset.base || '';
const quieto = matchMedia('(prefers-reduced-motion: reduce)').matches;
const movil = matchMedia('(max-width: 899px)').matches;
const viaje = $('.viaje');
document.documentElement.classList.add('js'); document.documentElement.classList.toggle('quieto', quieto);

/* ---------- Kraken en 3D: se carga aparte para no frenar la primera vista ---------- */
let kraken = null, fin = null; const est = { grow: 0, out: 0 };
const webgl = (() => { try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; } })();
if (webgl) import('./kraken.js').then(({ createKraken }) => {
  const cv = $('.kraken'); viaje.classList.add('con3d');
  kraken = createKraken(cv, { screen: `${base}/pantalla.webp`, small: movil });
  fin = createKraken($('.kraken-final'), { small: movil });
  if (quieto) { [kraken, fin].forEach((k) => { k.state.grow = 1; k.at(2); addEventListener('resize', () => k.at(2)); }); setTimeout(() => kraken.at(2), 900); return; }
  gsap.to(est, { grow: 1, duration: 1.5, ease: 'power2.out' });
  const ver = (k, el) => new IntersectionObserver(([e]) => (e.isIntersecting ? k.play() : k.stop())).observe(el);
  ver(kraken, cv); ver(fin, $('.final'));
  gsap.ticker.add(() => { kraken.state.grow = est.grow; kraken.state.out = est.out; });
  addEventListener('pointermove', (e) => { const x = (e.clientX / innerWidth) * 2 - 1, y = (e.clientY / innerHeight) * 2 - 1; for (const k of [kraken, fin]) { k.state.mx = x; k.state.my = y; } }, { passive: true });
  gsap.fromTo(fin.state, { grow: 0 }, { grow: 1, ease: 'none', scrollTrigger: { trigger: '.final', start: 'top 75%', end: 'bottom bottom', scrub: .15 } });
}).catch((e) => console.warn('Kraken 3D no disponible', e));

/* ---------- Desplazamiento y animaciones ----------
   Se usa el desplazamiento propio del navegador: una vuelta de rueda mueve la página al instante.
   Las escenas fijas empiezan en el primer píxel, son lineales y no tienen tramos muertos. */
const S = .15; // segundos que tarda la animación en alcanzar a la rueda
if (!quieto) {
  viaje.classList.add('on'); $('.videos').classList.add('on'); $('.etiquetas').classList.add('vivo');
  gsap.from('h1 span', { fontStretch: '55%', opacity: 0, y: 34, duration: .9, stagger: .08, ease: 'power3.out' });
  gsap.from('.hero .intro, .hero .acciones', { opacity: 0, y: 16, duration: .6, delay: .3, stagger: .08, ease: 'power2.out' });

  const K = ['left', 'top', 'width', 'height', 'borderRadius'], box = (fn) => Object.fromEntries(K.map((k) => [k, () => fn()[k]]));
  const caja = () => {
    const w = innerWidth, h = innerHeight; if (w < 900) { const a = w * .92; return { left: (w - a) / 2, top: h * .11, width: a, height: a, borderRadius: 14 }; }
    const der = w >= 1180 ? 122 : 40, a = Math.min(w * .61, (h * .8) * 1.6, w - der - w * .37); return { left: w - der - a, top: (h - a * .625) / 2 + 16, width: a, height: a * .625, borderRadius: 16 };
  };
  const lleno = () => (innerWidth < 900 ? { left: 0, top: innerHeight * .2, width: innerWidth, height: innerWidth, borderRadius: 0 } : { left: 0, top: 0, width: innerWidth, height: innerHeight, borderRadius: 0 });

  const m0 = $('.viaje .marco'), t0 = $('.viaje .texto');
  gsap.timeline({ defaults: { ease: 'none' }, scrollTrigger: { trigger: viaje, start: 'top top', end: 'bottom bottom', scrub: S, invalidateOnRefresh: true } })
    .to(est, { out: 1, duration: .5 }, 0).to('.hero', { yPercent: -46, duration: .42 }, 0).to('.hero', { autoAlpha: 0, duration: .24 }, .1).to('.nota-hero', { autoAlpha: 0, duration: .12 }, .02)
    .set('.primero', { visibility: 'visible' }, .47).fromTo('.primero', { opacity: 0 }, { opacity: 1, duration: .03 }, .47).set('.kraken', { visibility: 'hidden' }, .51)
    .fromTo(m0, box(lleno), { ...box(caja), duration: .32 }, .5).fromTo(t0, { autoAlpha: 0, x: -60 }, { autoAlpha: 1, x: 0, duration: .16 }, .72).fromTo($('img', m0), { scale: 1 }, { scale: 1.05, duration: .1, transformOrigin: '0 0' }, .82);

  // Video: cada pantalla sube y tapa a la anterior
  const pasos = $$('.videos .paso'), tv = gsap.timeline({ defaults: { ease: 'none' }, scrollTrigger: { trigger: '.videos', start: 'top top', end: 'bottom bottom', scrub: S, invalidateOnRefresh: true } });
  pasos.forEach((p, i) => {
    const m = $('.marco', p), t = $('.texto', p); gsap.set(p, { zIndex: i }); tv.set(m, box(caja), 0);
    if (i) tv.fromTo(m, { clipPath: 'inset(100% 0% 0% 0% round 16px)' }, { clipPath: 'inset(0% 0% 0% 0% round 16px)', duration: .82 }, i - .88).fromTo(t, { autoAlpha: 0, y: 70 }, { autoAlpha: 1, y: 0, duration: .3 }, i - .42);
    if (i < pasos.length - 1) tv.to(t, { autoAlpha: 0, y: -70, duration: .28 }, i + .2);
    tv.fromTo($('img', m), { scale: 1.16 }, { scale: 1, duration: i ? 1.05 : .9, transformOrigin: '0 0' }, Math.max(0, i - .88));
  });
  gsap.from(pasos[0], { yPercent: 14, ease: 'none', scrollTrigger: { trigger: '.videos', start: 'top 90%', end: 'top top', scrub: S } });

  // Lo que avanza por pasos: portadas y versos
  const porPasos = (els, marca, trigger, start, end) => { let ant = -1; ScrollTrigger.create({ trigger, start, end, onUpdate: (s) => { const n = Math.min(els.length, Math.round(s.progress * els.length)); if (n !== ant) { ant = n; els.forEach((e, i) => marca(e, i, n)); } } }); };
  porPasos($$('.discos li'), (e, i, n) => e.classList.toggle('ok', i < n), '.discos', 'top 82%', movil ? 'bottom 80%' : 'top 22%');
  porPasos($$('.letra li'), (e, i, n) => { const c = Math.max(1, n) - 1; e.classList.toggle('canta', i === c); e.classList.toggle('ya', i < c); }, '.letra ol', 'top 68%', 'bottom 52%');

  const mueve = (el, de, a, trigger, start = 'top bottom', end = 'bottom top') => gsap.fromTo(el, de, { ...a, ease: 'none', scrollTrigger: { trigger: trigger || el, start, end, scrub: S } });
  $$('.tira').forEach((el) => mueve(el, { xPercent: el.dataset.dir * -3 }, { xPercent: el.dataset.dir * 3 }, '.formatos'));
  $$('.cab, .importar > div:last-child, .ahorro > div, .historias > div:first-child, .artista > div:first-child, .pt, .vias li, .nube').forEach((el) => mueve(el, { y: 70, opacity: .15 }, { y: 0, opacity: 1 }, el, 'top 100%', 'top 72%'));
  $$('.recorte img').forEach((i) => mueve(i, { scale: 1.18 }, { scale: 1 }, i, 'top bottom', 'center 55%'));
  $$('.barras i').forEach((i) => mueve(i, { scaleX: 0 }, { scaleX: 1 }, '.barras', 'top 92%', 'top 50%'));
  mueve('.t0', { rotate: 0, marginLeft: 0 }, { rotate: -13, marginLeft: () => -Math.min(190, Math.max(90, innerWidth * .14)) }, '.abanico', 'top 90%', 'center 55%');
  mueve('.t2', { rotate: 0, marginLeft: 0 }, { rotate: 13, marginLeft: () => Math.min(190, Math.max(90, innerWidth * .14)) }, '.abanico', 'top 90%', 'center 55%');
  const bans = $$('.ban'); bans.slice(0, -1).forEach((b, i) => mueve(b, { scale: 1, filter: 'brightness(1)' }, { scale: .93 + i * .012, filter: 'brightness(.45)' }, bans[i + 1], 'top 85%', 'top 14%'));
  mueve('.mando', { yPercent: 22, rotate: 5 }, { yPercent: 0, rotate: 0 }, '.demo', 'top 95%', 'top 35%');
  gsap.from('.chat li', { opacity: 0, x: 50, stagger: .16, duration: .3, ease: 'back.out(1.6)', scrollTrigger: { trigger: '.peli', start: 'top 62%', toggleActions: 'play none none reverse' } });
  mueve('.grito', { fontStretch: '60%' }, { fontStretch: '125%' }, '.final', 'top 75%', 'bottom bottom');
}

/* ---------- Barra, menú y tentáculo índice ---------- */
const barra = $('.barra'), menu = $('.menu'), brazo = $('.brazo'), rect = $('#crece rect');
const cierra = (v) => { barra.classList.toggle('abierta', v); menu.setAttribute('aria-expanded', v); menu.textContent = v ? 'Cerrar' : 'Menú'; };
menu.onclick = () => cierra(!barra.classList.contains('abierta')); addEventListener('keydown', (e) => { if (e.key === 'Escape') cierra(false); });
const marcas = $$('.brazo a').map((a) => ({ id: a.dataset.id, el: document.getElementById(a.dataset.id), v: $(`[data-v="${a.dataset.id}"]`) }));
const inicio = (m) => (m.id === 'musica' && viaje.classList.contains('on') ? viaje.offsetTop + (viaje.offsetHeight - innerHeight) * .93 : m.el.getBoundingClientRect().top + scrollY);
const ys = $$('.vent').map((c) => +c.getAttribute('cy'));
function alBajar() {
  const y = scrollY; barra.classList.toggle('pegada', y > 40);
  brazo.classList.toggle('oculto', y < inicio(marcas[0]) - innerHeight * .3 || $('.final').getBoundingClientRect().top < innerHeight * .8);
  let h = 0; const p = marcas.map(inicio), aqui = y + innerHeight * .45;
  marcas.forEach((m, i) => { const ok = aqui >= p[i]; m.v.classList.toggle('lleno', ok); if (ok) { const sig = p[i + 1] ?? document.body.scrollHeight - innerHeight * .55, fr = Math.min(1, (aqui - p[i]) / (sig - p[i])); h = ys[i] + 22 + ((ys[i + 1] ?? 575) - ys[i]) * fr; } });
  rect.setAttribute('height', h);
}
addEventListener('scroll', alBajar, { passive: true }); addEventListener('resize', alBajar); alBajar();
$$('a[href^="#"]').forEach((a) => a.addEventListener('click', (e) => {
  const id = a.getAttribute('href').slice(1), el = document.getElementById(id); if (!el) return; e.preventDefault(); cierra(false);
  const y = id === 'inicio' ? 0 : id === 'musica' ? inicio({ id, el }) : el.getBoundingClientRect().top + scrollY - (['video', 'contenido'].includes(id) ? 0 : 20); scrollTo({ top: y, behavior: quieto ? 'auto' : 'smooth' });
  history.replaceState(null, '', `#${id}`); el.setAttribute('tabindex', '-1'); el.focus({ preventScroll: true });
}));

/* ---------- Demostración del control remoto ---------- */
const demo = $('[data-demo]'), estado = $('.estado', demo), linea = $('.tv-barra i', demo), bot = $('.pausa', demo); let seg = 109, reloj;
demo.addEventListener('click', (e) => {
  const a = e.target.closest('[data-a]')?.dataset.a; if (!a) return; demo.classList.add('tocado', 'viva'); estado.textContent = 'Enviando';
  clearTimeout(reloj); reloj = setTimeout(() => {
    if (a === 'pausa') { const p = demo.classList.toggle('en-pausa'); bot.setAttribute('aria-label', p ? 'Reproducir en la TV' : 'Pausar la TV'); } else { seg = Math.max(0, Math.min(300, seg + (a === 'mas' ? 10 : -10))); linea.style.width = `${seg / 3}%`; }
    estado.textContent = 'Recibido'; reloj = setTimeout(() => { estado.textContent = 'Conectado'; if (!demo.classList.contains('en-pausa')) demo.classList.remove('viva'); }, 1600);
  }, 260);
});

/* ---------- Instalar ---------- */
const tabs = $('[data-tabs]'); tabs.classList.add('tabs'); const bts = $$('[role=tab]', tabs);
const abre = (b) => bts.forEach((x) => { const s = x === b; x.setAttribute('aria-selected', s); x.tabIndex = s ? 0 : -1; document.getElementById(x.getAttribute('aria-controls')).classList.toggle('activo', s); });
bts.forEach((b, i) => { b.onclick = () => abre(b); b.onkeydown = (e) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { const n = bts[(i + d + bts.length) % bts.length]; abre(n); n.focus(); } }; });
$$('.copiar').forEach((b) => { b.onclick = async () => { try { await navigator.clipboard.writeText(b.previousElementSibling.textContent); b.textContent = 'Copiado'; } catch { b.textContent = 'Selecciónalo y copia'; } setTimeout(() => { b.textContent = 'Copiar'; }, 1800); }; });

document.fonts?.ready.then(() => ScrollTrigger.refresh()); addEventListener('load', () => ScrollTrigger.refresh());
window.__sitio = { est, get kraken() { return kraken; }, get fin() { return fin; } };
