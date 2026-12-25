// Stāvoklis, ievade un laika plūsma.
(function () {
  'use strict';
  const LL = window.LL, $ = (id) => document.getElementById(id);
  const root = document.documentElement, canvas = $('skats'), stage = $('liet'), again = $('velreiz'), mute = $('skana'), answer = $('atbilde');
  const params = new URLSearchParams(location.search);
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), mix = (a, b, t) => a + (b - a) * t;
  const ease = (k, dt) => 1 - Math.exp(-k * dt);

  const gl = LL.makeGL(canvas);
  if (!gl) { root.dataset.state = 'error'; return; }

  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const coarse = matchMedia('(pointer: coarse)').matches;
  const cores = navigator.hardwareConcurrency || 4, mem = navigator.deviceMemory || 4;
  let tier = params.get('kvalitate');
  if (!LL.TIERS[tier]) tier = !coarse ? 'high' : cores >= 8 && mem >= 6 ? 'mid' : 'low';
  let R = new LL.Renderer(canvas, gl, tier);
  const sound = (LL.sound = new LL.Sound());
  const MIN_POUR = 0.45, FALL = 3.4;

  const app = (LL.app = { state: 'idle', manual: false, R, tier });
  let view, cam, top, narrow, time = 0, form, held = false, auto = 0;
  let heat = 1, fire = 0, water = 1, handX = 0, handY = 0.5, idleT = 0;
  let landX = 0, flowLow = 0, gy = 0; // kur un cik metāla nonāk līdz dibenam; gy: cik dziļi ir kvēle
  let ladle, pourT, flow, aimX, aimY, impX, pulses, least, swayT, glow, drops, sources, drag = null, seedNext = params.get('forma');
  let frameSteam = [], reveal = 0;
  let base, body = null, act = '', actT = 0, candle = 0, show = null, floor = -1.7, emerged = 0, surfaced = true;
  const rnd = Math.random;

  // Izmērs no pašas lapas, nevis no loga: ar atvērtu tastatūru iPhone logs un lapa nav vienādi.
  const page = canvas.parentElement, pageW = () => page.clientWidth, pageH = () => page.clientHeight;
  function layout() {
    const w = pageW(), h = pageH(), asp = w / h;
    narrow = asp < 0.85;
    let H, W;
    if (narrow) { W = 2.06; H = Math.max(W / asp, 2.9); W = H * asp; }
    else { H = 2.72; W = H * asp; if (W < 3.0) { W = 3.0; H = W / asp; } }
    top = H * (narrow ? 0.32 : 0.41);
    const D = 4.4 * Math.max(1, (H / 2.5) * 0.8);
    // [skata x, augša, platums, augstums, kamera x, y, z, attālums līdz sienai]
    base = [0, top, W, H, 0, 0.17 * D / 4.4, D, 2.6];
    floor = narrow ? -1.78 : -1.46; // seklāks trauks: ūdens virsma un dibens ir vienā skatā
    if (body) { form.final(arrange); rig.snap(pack(show)); }
    look.snap(aimView());
    const cap = coarse ? 1.75 : 2;
    R.resize(w, h, Math.min(devicePixelRatio || 1, cap));
  }

  // Kamera uz atsperes: seko mērķim bez rāvieniem, lai starp posmiem nav griezuma.
  const shown = () => app.state === 'done' || app.state === 'foto';
  const spring = (use) => ({
    x: null, v: null,
    snap(t) { this.x = t.slice(); this.v = t.map(() => 0); use(this.x); },
    step(dt, t, k) { // kritiski slāpēta atspere, precīzs atrisinājums
      const e = Math.exp(-k * dt);
      for (let i = 0; i < t.length; i++) { const d = this.x[i] - t[i], c = this.v[i] + k * d; this.x[i] = t[i] + (d + c * dt) * e; this.v[i] = (this.v[i] - k * c * dt) * e; }
      use(this.x);
    },
  });
  const look = spring((x) => { view = x.slice(0, 4); cam = x.slice(4, 7); });
  // Svece, ēnas vieta un izmērs pārbīdās tikpat mīksti kā kamera.
  const pack = (s) => [...s.lamp, ...s.S, ...s.F, ...s.area];
  let light = null;
  const rig = spring((x) => { light = { lamp: x.slice(0, 3), S: x.slice(3, 6), F: x.slice(6, 9), area: x.slice(9, 13) }; });
  function aimView() {
    if (app.state === 'heat') { // tuvplāns, kas lēni tuvojas
      const H = (narrow ? 0.80 / (base[2] / base[3]) : 1.16) * (1 - 0.07 * heat), y = 0.44 + (top - 0.68) * 0.5;
      return [0.20, y + H * (narrow ? 0.36 : 0.30), H * base[2] / base[3], H, 0, base[5], base[6], base[7]];
    }
    if (shown() || act === 'lift') return show.view;
    if (act === 'fall' && app.state !== 'sink') { // kamera nolaižas līdzi līdz dibenam
      const H = Math.max(base[3], 2.75), k = H / base[3];
      return [0, H * 0.2 + (narrow ? 0.5 : 0), base[2] * k, H, 0, base[5], base[6], base[7]];
    }
    return base;
  }
  // Izstādes skats. Jautājums ir par ēnu, tāpēc tai jābūt lielai un metāls to nedrīkst aizsegt. Katrai formai un kadram izmēģina
  // vairākus sveces virzienus un ēnas palielinājumus: ēnu atbīda tieši tik tālu, lai starp abām paliek sprauga, un ņem lielāko.
  // asp: kadra malu attiecība; wl: kur kadrā ir ūdens līnija; roof, left: brīvās joslas skaņas pogai; P: formas punkti (x, y, z, resnums); quick: tikai leņķa izvēlei.
  let lastTurn = null;
  function showLayout(asp, wl, roof, left, R, P, quick) {
    const zw = 3.0 * R + 0.1, room = asp * (1 - left) / wl; // room: cik platas ir debesis pret augstumu
    const turns = room > 1.5 ? [0, 0.2, 0.42] : room > 0.95 ? [0.2, 0.5, 0.8, 1.1] : [0.8, 1.1, 1.35, Math.PI / 2];
    let best = null;
    for (const turn of turns) for (const m of quick ? [1.8] : [1.5, 1.75, 2.05]) {
      const n = [Math.cos(turn), Math.sin(turn)];
      let H = 5 * R / Math.min(1, asp), far = 2.2 * R, F = [-0.5 * far * n[0], R, 0], o = null; // o: labākais no soļiem, jo daži leņķi svārstās
      for (let it = 0; it < (quick ? 6 : 20); it++) {
        const D = 4.4 * Math.max(1, (H / 2.5) * 0.8), cy = 0.17 * D / 4.4, k = (D + zw) / D;
        const S = [(F[0] + far * n[0]) * k, cy + (F[1] + far * n[1] - cy) * k, -zw], lamp = F.map((x, a) => x + (x - S[a]) / (m - 1));
        const M = [9e9, -9e9, 9e9, -9e9], E = [9e9, -9e9, 9e9, -9e9]; // malas ekrānā: x, x, y, y
        let edge = -9e9, near = 9e9;
        for (let i = 0; i < P.length; i += 4) {
          const z = P[i + 2], a = D / (D - z), x = F[0] + P[i], y = F[1] + P[i + 1], r = P[i + 3] * a, u = x * a, v = cy + (y - cy) * a;
          const g = (lamp[2] + zw) / (lamp[2] - z), q = P[i + 3] * g / k, su = (lamp[0] + (x - lamp[0]) * g) / k, sv = cy + (lamp[1] + (y - lamp[1]) * g - cy) / k;
          M[0] = Math.min(M[0], u - r); M[1] = Math.max(M[1], u + r); M[2] = Math.min(M[2], v - r); M[3] = Math.max(M[3], v + r);
          E[0] = Math.min(E[0], su - q); E[1] = Math.max(E[1], su + q); E[2] = Math.min(E[2], sv - q); E[3] = Math.max(E[3], sv + q);
          edge = Math.max(edge, u * n[0] + v * n[1] + r); near = Math.min(near, su * n[0] + sv * n[1] - q);
        }
        const x0 = Math.min(M[0], E[0]), x1 = Math.max(M[1], E[1]), y0 = Math.min(M[2], E[2]), y1 = Math.max(M[3], E[3]);
        const t = H * wl, sky = t - H * roof, W = H * asp, cut = Math.max((x1 - x0) / (W * (0.94 - left)), (y1 - y0) / (sky - 0.03 * H));
        const c = { view: [0, t, W, H, 0, cy, D, zw], F: F.slice(), S, lamp, turn, area: [S[0], S[1], ...[0, 1].map((a) => R * m * 1.16 * Math.hypot(1, (S[a] - F[a]) / zw) + 0.12)] };
        c.shadow = Math.sqrt((E[1] - E[0]) * (E[3] - E[2]) / (W * t)); c.metal = Math.sqrt((M[1] - M[0]) * (M[3] - M[2]) / (W * t));
        const gap = near - edge, off = (x0 + x1) / 2 - W * left / 2;
        c.out = Math.max(0, x1 - W / 2, (left - 0.5) * W - x0, y1 - sky, -0.02 * H - y0) / H + Math.max(0, -gap) / H; // cik daudz iziet ārpus vai pārklājas
        if (!o || c.out < o.out || (c.out < 0.003 && c.shadow > o.shadow)) o = c;
        if (c.out < 0.003 && cut > 0.98) break;
        const e = it < 6 ? 1 : 0.6;
        far += e * (0.05 * R - gap); F[0] -= e * off; F[1] += e * ((sky + 0.03 * H) / 2 - (y0 + y1) / 2); H *= 1 + e * (cut - 1) + (it > 11 ? 0.01 : 0);
      }
      o.score = Math.pow(o.shadow, 0.65) * Math.pow(o.metal, 0.35) / (1 + (quick ? 12 : 200) * o.out) * (!quick && turn === lastTurn ? 1.06 : 1); // bez vajadzības svece pusi nemaina
      if (!best || o.score > best.score) best = o;
    }
    return best;
  }

  // Fotogrāfa skats: kartītes izkārtojums, nolikts tieši kadra rāmī; pārējais ekrāns ir tā turpinājums.
  let format = 'post';
  const cardLayout = () => { const f = LL.FORMATS[format]; return showLayout(f.w / f.h, f.top - 0.01, 0.025, 0, body.R, body.span); };
  function photoLayout() {
    const b = $('kadrs').getBoundingClientRect(), L = cardLayout(), k = L.view[3] / b.height;
    const v = L.view.slice(); v[0] = (pageW() / 2 - b.left - b.width / 2) * k; v[1] += b.top * k; v[2] = pageW() * k; v[3] = pageH() * k;
    return Object.assign({}, L, { view: v });
  }
  // Ekrānā ūdens līnija ir tieši virs teksta, lai aina aizņem visu brīvo vietu; stāvā ekrānā ēna paliek zem skaņas pogas.
  function screenLayout(P, quick) {
    const tall = pageW() < pageH() || root.classList.contains('raksta') /* augšā ir lauks */, b = mute.getBoundingClientRect(), wl = clamp($('laime').getBoundingClientRect().top / pageH() - 0.02, 0.36, 0.82);
    return showLayout(pageW() / pageH(), wl, tall ? clamp(b.bottom / pageH(), 0.03, 0.2) : 0.03, tall ? 0 : clamp(b.right / pageW(), 0, 0.3), body.R, P, quick);
  }
  const arrange = () => {
    // Pēc atlaišanas forma vēl griežas; kompozīciju rēķina leņķim, kurā tā apstāsies. Gatavajā skatā tā lēni šūpojas, tāpēc jāietilpst arī šūpu galiem.
    const end = LL.quat.spin(body.q, body.w.map((x) => x / 1.3), 1), q = body.free ? end : body.home;
    body.span = (app.state === 'foto' ? [0] : [0, -0.23, 0.12]).flatMap((a) => body.points(LL.quat.spin(q, [0, a, 0], 1)));
    show = app.state === 'foto' ? photoLayout() : screenLayout(body.span); lastTurn = show.turn;
    swayT = 0; // šūpas sākas no leņķa, kuram rēķināts kadrs; no vidus tās aizietu tālāk, nekā kadrā ir vietas
  };
  // Izstādes leņķis: no vairākiem nejaušiem tas, kura ēna no sveces puses ir raibākā un lielākā.
  function pickPose() {
    let top = -1;
    for (let i = 0; i < 9; i++) {
      const q = body.randomPose(), L = screenLayout(body.points(q), true), s = body.ragged(q, L.lamp.map((x, a) => x - L.F[a])) * L.score;
      if (s > top) { top = s; body.home = q; }
    }
  }

  // Katra dzimta iznāk pa reizei, pirms kāda atkārtojas; sēkla pati nosaka dzimtu.
  let bag = [], lastKind = -1;
  function pickSeed() {
    const n = LL.KINDS.length;
    if (form) lastKind = LL.KINDS.indexOf(form.kind); // kas tiešām iznāca, nevis ko solīja sēkla
    if (!bag.length) {
      bag = LL.KINDS.map((_, i) => i);
      for (let i = n - 1; i > 0; i--) { const j = (Math.random() * (i + 1)) | 0; [bag[i], bag[j]] = [bag[j], bag[i]]; }
    }
    if (bag[bag.length - 1] === lastKind) { // divas reizes pēc kārtas viena dzimta neiznāk
      if (bag.length > 1) bag.unshift(bag.pop()); else bag[0] = (lastKind + 1 + ((Math.random() * (n - 1)) | 0)) % n;
    }
    lastKind = bag.pop();
    return ((Math.random() * 1e8) | 0) * n + lastKind;
  }

  function fresh(keep) {
    const seed = seedNext ? Math.abs(Number(seedNext) | 0) || 1 : pickSeed();
    seedNext = null;
    form = app.form = new LL.Form(seed, narrow, floor);
    R.allocVolume(form);
    R.updateVolume(form);
    aimX = 0; aimY = 0.5; handX = 0; handY = 0.5;
    if (keep !== true) ladle = app.ladle = new LL.Ladle(0.25, top + 0.75);
    pulses = 0; least = 0;
    pourT = 0; flow = 0; flowLow = 0; landX = 0; gy = 0; impX = 0; punch = 0; wasHit = 0; dry = 9; swayT = 0; glow = 0; reveal = 0; body = app.body = null; act = ''; emerged = 0; R.prev = null;
    answer.value = ''; // jauna ēna, jauna atbilde
    set('idle');
  }

  const POUR_LABEL = stage.getAttribute('aria-label');
  function set(s) {
    app.state = s; root.dataset.state = s;
    stage.setAttribute('aria-label', shown() ? 'Pagriezt alvu. Bultiņas groza formu un tās ēnu.' : POUR_LABEL);
  }

  // ------------------------------------------------------------ ievade
  function press() {
    if (!held && app.state === 'pour') pulses++; // pauze lejot arī ietekmē formu
    held = true;
    sound.start();
    if (!lit) ignite();
    if (!form || app.state === 'heat') return; // vēl kūst: lies, tiklīdz būs gatavs
    if (app.state === 'idle' || (app.state === 'settle' && !act)) begin();
  }
  function begin() {
    if (ladle.empty) return;
    if (app.state === 'idle') { handX = aimX; handY = aimY; } // vieta, kur pieskārās, vēl nav kustība
    least = app.state === 'idle' ? MIN_POUR : pourT + 0.15; pulses++;
    set('pour');
  }
  function release() { held = false; }

  stage.addEventListener('pointerdown', (e) => {
    if (e.button) return;
    stage.setPointerCapture(e.pointerId);
    answer.blur(); // pieskāriens ainai aizver tastatūru
    if (shown()) { drag = { x: e.clientX, y: e.clientY, id: e.pointerId }; root.classList.add('drag'); return; }
    if (e.pointerType === 'mouse') aim(e); else grip = { x: e.clientX, y: e.clientY, id: e.pointerId };
    press();
  });
  stage.addEventListener('pointermove', (e) => {
    if (drag && drag.id === e.pointerId) {
      const k = 5.2 / Math.min(pageW(), pageH()), dx = (e.clientX - drag.x) * k, dy = (e.clientY - drag.y) * k;
      drag.x = e.clientX; drag.y = e.clientY;
      body.q = LL.quat.spin(body.q, [dy, dx, 0], 1);
      body.w = [mix(body.w[0], dy * 45, 0.3), mix(body.w[1], dx * 45, 0.3), 0];
      body.free = true; turn(Math.hypot(dx, dy));
    } else if (e.pointerType === 'mouse') aim(e);
    else if (grip && grip.id === e.pointerId) pull(e);
  });
  const up = () => {
    if (drag && body) arrange(); // pagrieztai formai ēna var būt garāka: kamera atkāpjas
    drag = null; grip = null; root.classList.remove('drag'); release(); };
  for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) stage.addEventListener(n, up);
  addEventListener('blur', up);
  for (const n of ['pointerup', 'click']) stage.addEventListener(n, () => { sound.prepare(); sound.start(); });
  stage.addEventListener('contextmenu', (e) => e.preventDefault());
  // Pirksts kausiņu velk no vietas, kur tas ir, tikpat tālu, cik kustas pats. Agrāk augstumu noteica pieskāriena vieta, un ar īkšķi ekrāna apakšā zemāk vairs netika.
  let grip = null;
  function pull(e) {
    const m = narrow ? 0.34 : 0.55, k = base[3] / pageH();
    aimX = clamp(aimX + (e.clientX - grip.x) * k, -m, m); aimY = clamp(aimY - (e.clientY - grip.y) * k / (top - 0.24 - 0.44), 0, 1);
    grip.x = e.clientX; grip.y = e.clientY;
  }
  // Pele: kausiņš seko kursoram jau pirms liešanas.
  function aim(e) { const m = narrow ? 0.34 : 0.55; aimX = clamp((e.clientX / pageW() - 0.5) * base[2] * 0.8, -m, m); aimY = clamp(1.12 - e.clientY / pageH() * 1.25, 0, 1); }

  let viaKey = false;
  stage.addEventListener('keydown', (e) => {
    if (e.key === ' ' || e.key === 'Enter') {
      e.preventDefault();
      if (!e.repeat && !shown()) { viaKey = true; press(); }
    } else if (e.key.startsWith('Arrow')) {
      const x = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0, y = e.key === 'ArrowUp' ? -1 : e.key === 'ArrowDown' ? 1 : 0;
      e.preventDefault();
      if (shown()) { body.w[0] = clamp(body.w[0] + y * 0.8, -2.5, 2.5); body.w[1] = clamp(body.w[1] + x * 0.8, -2.5, 2.5); body.free = true; turn(0.25); arrange(); }
      else { const m = narrow ? 0.34 : 0.55; aimX = clamp(aimX + x * 0.09, -m, m); aimY = clamp(aimY - y * 0.12, 0, 1); }
    }
  });
  stage.addEventListener('keyup', (e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); release(); } });
  // Ekrānlasītājs sūta tikai klikšķi bez turēšanas: izlejam vidēju porciju.
  stage.addEventListener('click', (e) => {
    if (e.detail === 0 && !viaKey) { if (!lit) ignite(); else if (app.state === 'idle') { auto = 4; press(); } }
    viaKey = false;
  });
  again.addEventListener('click', () => { if (app.state === 'done') { set('sink'); act = 'fall'; actT = 0; body.w = [0.5, 0.2, -0.4]; stage.focus({ preventScroll: true }); } });
  mute.addEventListener('click', () => {
    sound.set(!sound.on);
    mute.textContent = sound.on ? 'Izslēgt skaņu' : 'Ieslēgt skaņu';
  });

  // ------------------------------------------------------------ pilieni
  function drop(type, x, y, z, vx, vy, vz, r, heat) {
    if (drops.length < 380) drops.push({ type, x, y, z, vx, vy, vz, r, heat, t: 0, ph: rnd() * 6.28 });
  }
  // Sīko burbuļu mākonis ap karsto metālu. Savs saraksts, lai tas neatņem vietu lāsēm un lielajiem burbuļiem.
  let mist = [], fizz = 0;
  const MIST = LL.MIST[tier];
  function puffMist(dt, deep, calm) {
    const wet = Math.max(flow, flowLow), top = Math.min(-0.02, ladle.top), low = Math.min(top - 0.05, Math.max(ladle.bot, deep));
    fizz = calm ? 0 : Math.min(MIST, fizz + dt * MIST * (ladle.air ? wet : 0));
    while (fizz > 1) {
      fizz--;
      if (mist.length >= MIST) continue;
      // Trešdaļa rodas uz karstās kaudzes, pārējie gar strūklu, visblīvāk pie virsmas, kur metāls tikko iegājis ūdenī.
      const pile = form.pile && rnd() < 0.33, q = rnd(), y = top + (low - top) * q * Math.sqrt(q), i = clamp(Math.round((y - ladle.span[0]) / (ladle.span[1] || 1)), 0, 39);
      const p = pile ? toWorld(form.at((rnd() * form.nNodes) | 0)) : [ladle.out[i * 4 + 1] > 0 ? ladle.out[i * 4] : impX, y, 0], a = rnd() * 6.28, w = Math.sqrt(rnd()), v = 0.08 + 0.3 * rnd(), soft = rnd() < 0.16; // daļa ir mīksta dūmaka
      mist.push({ x: p[0] + Math.cos(a) * w * 0.07, y: p[1] + (rnd() - 0.5) * 0.06, z: p[2] + Math.sin(a) * w * 0.07, vx: Math.cos(a) * v, vy: pile ? 0.1 : -0.9 * rnd(), vz: Math.sin(a) * v, r: soft ? 0.085 + 0.075 * rnd() : 0.0034 + rnd() * rnd() * 0.0055, soft, t: 0, life: 0.6 + 0.9 * rnd(), ph: rnd() * 6.28 });
    }
  }
  function stepMist(dt, n) {
    const s = R.dropData;
    for (let i = mist.length - 1; i >= 0; i--) {
      const d = mist[i]; d.t += dt;
      d.vx *= Math.exp(-2.2 * dt); d.vz *= Math.exp(-2.2 * dt); d.vy += ((d.soft ? 0.12 : 0.1 + d.r * 20) - d.vy) * ease(2.6, dt); // metāls tos parauj līdzi, tad tie lēni ceļas
      d.x += (d.vx + Math.sin(d.t * 6 + d.ph) * 0.03) * dt; d.y += d.vy * dt; d.z += d.vz * dt;
      if (d.t > d.life || d.y > (d.soft ? -0.03 : -d.r)) { mist[i] = mist[mist.length - 1]; mist.pop(); continue; }
      const o = n++ * 8;
      s[o] = d.x; s[o + 1] = d.y; s[o + 2] = d.z; s[o + 3] = d.soft ? d.r * (0.6 + 0.7 * d.t) : d.r; s[o + 4] = d.soft ? 3 : 1; s[o + 5] = (d.soft ? 0.26 : 3.6) * Math.min(1, d.t * (d.soft ? 5 : 12)) * Math.min(1, (d.life - d.t) * 3); s[o + 6] = d.soft ? d.ph * 0.01 : 0; s[o + 7] = d.soft ? 0.25 : 0; // dūmakai: raksta numurs un izstiepums augšup
    }
    return n;
  }
  function stepDrops(dt) {
    const s = R.dropData;
    let n = 0;
    for (let i = drops.length - 1; i >= 0; i--) {
      const d = drops[i];
      d.t += dt;
      if (d.type === 1) { // burbulis
        d.vy += (0.32 + d.r * 14 - d.vy) * ease(3, dt);
        d.x += (d.vx + Math.sin(d.t * 5 + d.ph) * 0.05) * dt; d.y += d.vy * dt; d.z += d.vz * dt;
        d.vx *= 1 - 1.5 * dt; d.vz *= 1 - 1.5 * dt;
        if (d.y > -d.r) { sources.push([d.x, d.z, 0.05, d.r * 0.05]); drops.splice(i, 1); continue; }
      } else {
        const wet = d.y < 0;
        if (wet) { d.vy += ((d.type === 0 ? -1.5 : -0.5) - d.vy) * ease(5, dt); d.vx *= 1 - 4 * dt; d.vz *= 1 - 4 * dt; }
        else d.vy -= FALL * dt;
        const y0 = d.y;
        d.x += d.vx * dt; d.y += d.vy * dt; d.z += d.vz * dt;
        if (d.type === 0 && d.y < form.floor + d.r) { d.y = form.floor + d.r; d.vx = d.vy = d.vz = 0; } // metāla lodīte paliek uz dibena
        d.heat *= Math.exp(-dt * (wet ? 5 : 0.7));
        if (y0 > 0 && d.y <= 0) {
          sources.push([d.x, d.z, 0.055, -Math.min(0.02, d.r * 0.35)]);
          if (d.type === 2) { drops.splice(i, 1); continue; }
          if (d.r > 0.012) drop(1, d.x, -0.03, d.z, 0, 0, 0, 0.004 + rnd() * 0.006, 0.8);
        }
        if (d.y < view[1] - view[3] - 0.2 || (d.type === 0 && d.t > 3.2)) { drops.splice(i, 1); continue; }
      }
      const o = n * 8, fast = d.type === 1 ? 0 : Math.min(0.5, Math.hypot(d.vx, d.vy) * 0.16), l = Math.hypot(d.vx, d.vy) || 1;
      const grow = Math.min(1, d.t * 14 + 0.2);
      s[o] = d.x; s[o + 1] = d.y; s[o + 2] = d.z; s[o + 3] = d.r * grow * (d.type === 0 ? clamp((3.2 - d.t) / 1.2, 0, 1) : 1);
      s[o + 4] = d.type; s[o + 5] = d.type === 1 ? d.heat * Math.min(1, d.t * 5) : d.heat; s[o + 6] = d.vx / l * fast; s[o + 7] = d.vy / l * fast;
      n++;
    }
    return n;
  }

  // ------------------------------------------------------------ laiks
  const uvX = (x) => (x - view[0]) / view[2] + 0.5, uvY = (y) => 1 - (view[1] - y) / view[3];
  const toWorld = (p) => (body ? LL.quat.rot(body.q, [p[0] - body.C[0], p[1] - body.C[1], p[2] - body.C[2]]).map((x, i) => x + body.pos[i]) : p);
  let drip = 0;
  function moveBody(dt, calm) {
    actT += dt;
    const y0 = body.pos[1], F = show.F, sinking = app.state === 'sink';
    if (act === 'fall') {
      const was = body.touched;
      body.fall(dt, sinking ? -99 : form.floor);
      if (!was && body.touched && !calm) for (let i = 0; i < 34; i++) { const a = rnd() * 6.28, v = 0.1 + rnd() * 0.5; drop(1, body.low[0] + Math.cos(a) * 0.08, form.floor + 0.03, body.low[2] + Math.sin(a) * 0.08, Math.cos(a) * v, 0, Math.sin(a) * v, 0.003 + rnd() * rnd() * 0.013, 0.9); }
      if (sinking) {
        reveal = 0; delete root.dataset.reveal;
        if (body.pos[1] < base[1] - base[3] - body.R * 0.6 && actT > 1.5) { fresh(); if (held) begin(); return; }
      } else if (form.fluid <= 0.15 && form.pourGlow < 0.16 && actT > 0.4) {
        act = 'lift'; actT = 0; surfaced = false;
        // tikai tagad forma ir gandrīz galā: agrāk aprēķināts leņķis un kadrs vairs nederētu
        form.final((f) => { body.measure(f); pickPose(); arrange(); });
        rig.snap(pack(show)); form.free = true;
      }
    } else if (act === 'lift') {
      const k = 1 - Math.pow(1 - clamp(actT / 0.9, 0, 1), 2); // atspere uzņem spēku pakāpeniski
      body.lift(dt, F, 12 * k);
      const far = Math.hypot(body.pos[0] - F[0], body.pos[1] - F[1], body.pos[2] - F[2]);
      if (!reveal && far < body.R * 0.45) { reveal = 0.001; root.dataset.reveal = '1'; }
      if (far < 0.09 && actT > 1.1) { act = ''; set('done'); body.measure(form); arrange(); } // ceļot zariņi vēl pastiepās
    } else if (shown()) {
      if (!body.free || Math.hypot(...body.w) < 0.05) swayT += dt; // kamēr forma griežas, šūpas aizietu pa citu asi
      for (let i = 0; i < 3; i++) body.pos[i] += (F[i] - body.pos[i]) * ease(3, dt);
      if (!drag) {
        const s = calm || app.state === 'foto' ? 0 : 0.055 * Math.cos(swayT * 0.33) * Math.min(1, swayT / 2);
        if (body.free) {
          const f = (1 - Math.exp(-dt * 1.3)) / 1.3; // precīzi, lai arī lēnā telefonā forma apstājas tur, kur kompozīcija to gaida
          body.q = LL.quat.spin(body.q, [body.w[0], body.w[1] + s * dt / f, body.w[2]], f);
          for (let i = 0; i < 3; i++) body.w[i] *= Math.exp(-dt * 1.3);
        } else { body.home = LL.quat.spin(body.home, [0, s, 0], dt); body.face(dt, 12); }
      }
      body.lift(0, F, 0); // tikai zemākais punkts pilieniem
    }
    // virsmas šķelšana un pilēšana
    const vy = (body.pos[1] - y0) / Math.max(dt, 1e-3);
    if (body.wet > 0.02 && body.wet < 0.97) {
      sources.push([body.pos[0] + (rnd() - 0.5) * body.R, body.pos[2] + (rnd() - 0.5) * body.R * 0.5, 0.13, clamp(vy, -2, 1) * 0.0022]);
      if (vy < -0.8 && !calm) for (let i = 0; i < 4; i++) { const a = rnd() * 6.28; drop(2, body.pos[0] + Math.cos(a) * body.R * 0.5 * rnd(), 0.02, Math.sin(a) * body.R * 0.4, Math.cos(a) * 0.5, 0.6 + rnd() * 1.3, Math.sin(a) * 0.3, 0.005 + rnd() * 0.009, 0); }
    }
    if (body.low[1] > 0) emerged += dt;
    if (act === 'lift' && !surfaced && body.wet < 0.92) { surfaced = true; sound.rise(); }
    if (act === 'lift' || shown()) {
      drip += dt * (body.pos[1] > 0 ? 55 * Math.exp(-emerged * 0.9) * (1 - body.wet) + (emerged < 14 ? 0.7 : 0) : 0);
      while (drip > 1) {
        drip--;
        let b = null; // no zemākajiem galiem pil biežāk
        for (let i = 0; i < 5; i++) { const p = toWorld(form.at((rnd() * form.nNodes) | 0)); if (p[1] > 0.03 && (!b || p[1] < b[1])) b = p; }
        if (b) drop(2, b[0], b[1] - 0.015, b[2], 0, -0.05, 0, 0.0055 + rnd() * 0.006, 0);
      }
    }
    const lit = shown() ? 1 : act === 'lift' ? clamp((body.pos[1] / F[1] - 0.05) / 0.8, 0, 1) : 0;
    candle += (lit * lit * (3 - 2 * lit) - candle) * ease(sinking ? 3.5 : 2.6, dt);
    if (candle < 0.002) candle = 0;
  }

  // Mirklis, kad metāls trāpa ūdenī: tvaiks, viļņi, lāses, kvēle, skaņa un vibrācija reizē.
  let punch = 0, wasHit = 0, dry = 9;
  function impact(k, calm) {
    punch = k;
    sound.strike(k);
    if (calm) return;
    if (coarse && navigator.vibrate && sound.on) navigator.vibrate(Math.round(10 + 14 * k));
    for (let i = 0; i < 46 * k; i++) { // ūdens lāses slaidā vainagā, starp tām dažas karstas metāla
      const a = rnd() * 6.28, v = 0.25 + rnd() * 0.55, metal = rnd() < 0.24;
      drop(metal ? 0 : 2, impX + Math.cos(a) * 0.05, 0.02, Math.sin(a) * 0.05, Math.cos(a) * v, (0.7 + rnd() * rnd() * 1.6) * Math.sqrt(k), Math.sin(a) * v * 0.7, metal ? 0.005 + rnd() * rnd() * 0.012 : 0.004 + rnd() * rnd() * 0.010, 0.9);
    }
    for (let i = 0; i < 30 * k; i++) { const a = rnd() * 6.28, v = 0.1 + rnd() * 0.5; drop(1, impX + Math.cos(a) * 0.04, -0.05 - rnd() * 0.12, Math.sin(a) * 0.05, Math.cos(a) * v, -0.5 * rnd(), Math.sin(a) * v, 0.003 + rnd() * rnd() * 0.012, 0.9); }
  }

  const tried = new Set(); // lešanas veidi, ko cilvēks jau mēģinājis
  let jacket = 0, puff = 0, spit = 0, bub = 0, lastFlow = 0;

  function step(dt) {
    time += dt;
    const calm = still.matches;
    sources = []; frameSteam = [];
    if (auto > 0 && (auto -= dt) <= 0) release();

    // kausiņš un strūkla
    const gone = act || shown() || app.state === 'sink', lo = 0.44, hi = top - 0.24;
    const pouring = app.state === 'pour' && (held || pourT < least) && !ladle.empty, bob = calm ? 0 : 0.008 * Math.sin(time * 1.6);
    // cik ātri kustas roka (nevis kausiņš, kas pats ieslīd)
    const hand = Math.hypot(aimX - handX, (aimY - handY) * (hi - lo) * 0.6) / Math.max(dt, 1e-3); handX = aimX; handY = aimY;
    if (app.state === 'pour') { ladle.speed += (hand - ladle.speed) * ease(3, dt); ladle.most = Math.max(ladle.most, ladle.speed); }
    idleT = app.state === 'idle' ? idleT + dt : 0;
    const nod = !calm && !tried.size && idleT > 1.2 ? 0.085 * Math.pow(Math.max(0, Math.sin((idleT - 1.2) * 1.9)), 3) : 0;
    fire = Math.max(0, fire - dt / 0.55); water = Math.min(1, water + dt / 1.1);
    const at = [gone ? 1.1 : aimX, gone ? Math.max(top, show ? show.view[1] : 0) + 0.9 : lo + (hi - lo) * aimY + bob];
    for (let n = Math.ceil(dt * 30), i = 0; i < n; i++) ladle.step(dt / n, at, pouring, calm, nod, gone ? -0.16 : form.pile ? form.Y - 0.03 : form.floor + 0.02); // lēnā telefonā kadrs ir garš, tāpēc strūklu rēķina sīkāk
    ladle.drips(dt, pouring, (x, y, r) => gone || drop(0, x, y, 0, ladle.vx * 0.5, -0.1, 0, r, 0.95));
    ladle.high += (aimY - ladle.high) * // roka, nevis kausiņš, kas sākumā vēl slīd no augšas
      ease(app.state === 'pour' ? 2.5 : 8, dt);
    const hit = Math.min(1, ladle.hit);
    const struck = hit > 0 && wasHit <= 0 && dry > 0.12; // metāls tikko trāpīja ūdenī
    if (struck) impX = clamp(ladle.hx, -0.75, 0.75);
    if (hit > 0) { impX += (clamp(ladle.hx, -0.75, 0.75) - impX) * ease(22, dt); pourT += dt; }
    else if (!gone && !ladle.air) impX += (ladle.x - impX) * ease(3, dt);
    flow += (hit - flow) * ease(hit > flow ? 14 : 7, dt);
    if (app.state === 'pour' && !pouring && ladle.q < 0.03 && !ladle.air && hit <= 0 && ladle.land <= 0 && form.pile) { set('settle'); advise(); }

    // forma
    if ((form.alive || !body) && (app.state === 'pour' || app.state === 'settle')) {
      // Ja viss metāls izšķīdis pa ceļam, maza porcija tomēr nonāk lejā: katrs lējums dod formu.
      const lost = app.state === 'pour' && !pouring && !form.pile && pourT > 0 && dry > 1, land = lost ? 1 : Math.min(1, ladle.land);
      if (land > 0 && !lost) landX = form.pile ? landX + (clamp(ladle.lx, -0.75, 0.75) - landX) * ease(14, dt) : clamp(ladle.lx, -0.75, 0.75);
      flowLow += (land - flowLow) * ease(land > flowLow ? 20 : 9, dt);
      form.update(dt, land > 0 ? flowLow : 0, landX, calm ? 0.25 : 1, { high: ladle.high, speed: ladle.speed, pulses }, hit > 0 ? flow : 0, impX);
      if (form.drops) { // porcija atsitas pret dibenu vai kaudzi
        const first = form.limbs.length <= form.drops; sound.land(first ? 1 : 0.35 + 0.3 * rnd()); form.drops = 0;
        if (!calm) for (let i = first ? 44 : 12; i > 0; i--) { const a = rnd() * 6.28, v = 0.12 + rnd() * 0.65; drop(1, landX + Math.cos(a) * 0.06, form.Y + 0.02, Math.sin(a) * 0.06, Math.cos(a) * v, 0.15, Math.sin(a) * v, 0.003 + rnd() * rnd() * 0.013, 0.9); }
      }
      for (const [node, k] of form.pops.splice(0)) { // zars izšāvās: no gala atraujas tvaika burbuļi
        const p = toWorld(form.at(node)), dx = p[0] - landX, dy = p[1] - form.Y, l = Math.hypot(dx, dy) || 1;
        sound.crackle(0.2 + 0.45 * k);
        for (let i = 4 + 12 * k; i > 0; i--) { const v = (0.15 + 0.5 * rnd()) * (0.5 + k); drop(1, p[0] + (rnd() - 0.5) * 0.07, p[1] + (rnd() - 0.5) * 0.07, p[2] + 0.04 + (rnd() - 0.5) * 0.08, dx / l * v + (rnd() - 0.5) * 0.3, dy / l * v, (rnd() - 0.5) * 0.3, 0.005 + rnd() * rnd() * 0.021, 1); }
      }
      R.updateVolume(form);
      if (app.state === 'settle' && !act && form.fluid < 0.78) { // atraujas no virsmas
        form.final((f) => { body = app.body = new LL.Body(f); lastTurn = null; arrange(); });
        body.lie(form);
        body.w = [(rnd() - 0.5) * 0.15, 0, (rnd() - 0.5) * 0.2]; // tas jau guļ uz dibena
        rig.snap(pack(show));
        act = 'fall'; actT = 0;
        R.prev = null; // mainās atskaites punkts, nevis vieta: izlīdzināšana te nedrīkst meklēt vēsturi citur
      }
    }
    if (struck) impact((dry > 5 ? 1 : 0.6) * (0.72 + 0.5 * ladle.fast), calm);
    dry = hit > 0 ? 0 : dry + dt; wasHit = hit; punch *= Math.exp(-dt * 6.5); if (punch < 0.01) punch = 0;
    for (const s of form.shed.splice(0)) { drop(0, ...s[0], ...s[1], s[2], s[3]); if (!calm) sound.crackle(0.35); }
    glow += (Math.min(1.5, (form.pourGlow || 0) * (0.35 + 0.65 * flow) + punch * 0.9) - glow) * ease(punch > 0.3 ? 30 : 9, dt);
    if (body) moveBody(dt, calm);
    if (body) rig.step(dt, pack(show), 3);
    look.step(dt, aimView(), act === 'lift' || shown() ? 2.7 : app.state === 'sink' ? 2.6 : 1.9);

    // šļakatas, burbuļi, viļņi
    const deep = form.pile ? form.Y : ladle.bot; gy += ((flow > 0.02 || flowLow > 0.02 ? Math.min(0, deep) : gy) - gy) * ease(16, dt); // kvēle krīt līdzi metālam
    if (!calm && ladle.air) { // tvaika apvalks ap strūklu zem ūdens
      const d = Math.min(0, ladle.bot); jacket += dt * 110 * Math.max(flow, flowLow) * Math.min(1, -d);
      while (jacket > 1) { // burbuļi rodas uz pašas strūklas, visvairāk tur, kur tā trūkst; tur atdalās arī pa lodītei
        jacket--;
        const O = ladle.out, i = (rnd() * 40) | 0, y = ladle.span[0] + i * ladle.span[1], torn = O[i * 4 + 3];
        if (y > Math.min(-0.02, ladle.top) || y < d || O[i * 4 + 1] <= 0) continue;
        for (let n = torn > 0.4 ? 3 : 1; n; n--) drop(1, O[i * 4] + (rnd() - 0.5) * 0.08, y, (rnd() - 0.5) * 0.08, (rnd() - 0.5) * 0.35, -0.3, (rnd() - 0.5) * 0.3, 0.0025 + rnd() * rnd() * 0.012, 0.9);
        if (torn > 0.5 && rnd() < 0.10) drop(0, O[i * 4] + (rnd() - 0.5) * 0.05, y, (rnd() - 0.5) * 0.05, (rnd() - 0.5) * 0.5, -1.1, (rnd() - 0.5) * 0.4, 0.007 + rnd() * rnd() * 0.012, 0.85);
      }
    }
    const hitNow = flow - lastFlow; lastFlow = flow;
    if (punch > 0.25) sources.push([impX, 0, 0.10, -0.0085 * punch * (calm ? 0.35 : 1)]);
    if (flow > 0.05) {
      sources.push([impX, 0, 0.075, (0.0010 * Math.sin(time * 23) + 0.0008 * (rnd() - 0.5) - (hitNow > 0 ? hitNow * 0.012 : 0)) * flow * (calm ? 0.35 : 1)]);
      if (!calm) {
        spit += dt * flow * (pourT < 0.35 ? 150 : 46);
        while (spit > 1) {
          spit--;
          const a = rnd() * 6.28, v = 0.18 + rnd() * 0.5, m = rnd() < 0.72 ? 0 : 2;
          if (rnd() < 0.3) sound.crackle(0.2 + 0.6 * rnd());
          drop(m, impX + Math.cos(a) * 0.05, 0.02, Math.sin(a) * 0.05, Math.cos(a) * v, 0.5 + rnd() * rnd() * 1.5, Math.sin(a) * v * 0.6, m ? 0.005 + rnd() * 0.007 : 0.0075 + Math.pow(rnd(), 3) * 0.022, 0.35 + rnd() * 0.5);
        }
      }
    }
    const warm = Math.max(flow, form.fluid * (form.pile ? 0.8 : 0) * (app.state === 'settle' ? 1 : flow));
    if (warm > 0.05 && form.pile && !calm) {
      bub += dt * warm * 46;
      while (bub > 1) {
        bub--;
        const p = toWorld(form.at((rnd() * form.nNodes) | 0));
        if (p[1] < -0.05) drop(1, p[0], p[1], p[2] + 0.05, (rnd() - 0.5) * 0.25, 0, (rnd() - 0.5) * 0.2, 0.003 + rnd() * rnd() * 0.011, 0.9);
      }
    }
    if (!calm && rnd() < dt * 0.7) drop(1, (rnd() - 0.5) * view[2], view[1] - view[3], 0.2 - rnd(), 0, 0, 0, 0.002 + rnd() * 0.003, 0.45);
    puffMist(dt, deep, calm);
    app.nMist = mist.length; app.nDrops = stepMist(dt, stepDrops(dt));
    R.stepWaves(dt, sources);

    // tvaiks
    const wy = uvY(0), sm = (calm ? 0.4 : 1) * (narrow ? 0.5 : 1.15), st = Math.max(flow, form.fluid * 0.42 * (app.state === 'settle' && act !== 'lift' ? 1 : 0));
    if (st > 0.02) for (let i = 0; i < 6; i++) {
      const w = [-0.42, -0.24, -0.07, 0.1, 0.27, 0.46][i] * (0.75 + 0.45 * Math.sin(time * 0.7 + i * 2.1)), g = 0.5 + 0.5 * Math.sin(time * (2.1 + i * 0.6) + i * 1.9);
      frameSteam.push({ x: uvX(impX + w), y: wy + 0.012, r: 0.009 + 0.008 * g, d: st * sm * (3 + 11 * g * g), vx: w * 0.8 + 0.9 * Math.sin(time * 2.3 + i * 4), vy: st * (1.0 + 1.3 * g) });
    }
    if (punch > 0.06) for (let i = 0; i < 4; i++) { // pirmais tvaika uzliesmojums: saraustīti mutuļi uz augšu, katru reizi citādi
      const w = (i - 1.5) * 0.075 + 0.05 * Math.sin(time * 31 + i * 2.6), g = 0.5 + 0.5 * Math.sin(time * 19 + i * 4.1);
      frameSteam.unshift({ x: uvX(impX + w), y: wy + 0.012 + 0.02 * g, r: 0.010 + 0.010 * g, d: (16 + 40 * g) * punch * sm, vx: (w * 7 + 1.6 * Math.sin(time * 23 + i * 3.3)) * punch, vy: (2.2 + 5.5 * g) * punch });
    }
    if (reveal > 0) { // laime iznirst no tvaika: mākonis uzvirmo no tekstā stāvošās vietas
      reveal += dt;
      if (reveal < 1.5) {
        const q = box, k = Math.sin(Math.min(1, reveal / 1.5) * Math.PI);
        for (let i = 0; i < 6; i++) frameSteam.push({ x: q.x + (i / 5 - 0.5) * q.w * 1.05, y: q.y - 0.01 + 0.02 * Math.sin(i * 2.2), r: 0.034, d: 3.1 * k * sm, vx: 0.5 * Math.sin(time * 2 + i * 2.4), vy: 0.55 * k });
      }
    }
    // tikai laimes tvaiks drīkst būt zem ūdens līnijas
    R.stepSteam(Math.min(dt, 1 / 40), frameSteam, reveal > 0 && reveal < 7 ? -1 : wy, time);
    if (app.state === 'settle' && form.fluid > 0.05 && rnd() < dt * 16 * form.fluid) sound.crackle(0.12 + 0.3 * rnd());
    sound.update(flow, form.pile && !shown() && app.state !== 'sink' ? form.fluid : 0);
  }
  let box = { x: 0.5, y: 0.16, w: 0.3 };
  function measure() {
    const b = $('laime').getBoundingClientRect();
    box = { x: (b.left + b.width / 2) / pageW(), y: 1 - (b.top + b.height / 2) / pageH(), w: b.width / pageW() };
  }

  function draw() {
    R.draw(scene(view, cam, ladle, body ? light : null, body ? body.pos : [0, 0, 0], look.x[7]));
  }
  const ONE = [1, 0, 0, 0, 1, 0, 0, 0, 1], ZERO = [0, 0, 0];
  function scene(v, c, spoon, sh, pos, wall) {
    // liesma plīvo, un līdz ar to arī ēna
    const t = time, k = still.matches ? 0 : 1, fl = [0.5 * Math.sin(t * 7.3) + 0.5 * Math.sin(t * 11.9 + 1), 0.6 * Math.sin(t * 5.1 + 2) + 0.4 * Math.sin(t * 13.7), 0];
    const lamp = sh ? sh.lamp.map((x, i) => x + fl[i] * 0.013 * k) : [0, 1, 2], a = sh ? sh.area : [0, 0, 1, 1];
    const l = sh ? sh.lamp.map((x, i) => x - sh.S[i]) : [0, 0, 1], len = Math.hypot(...l), dir = sh ? sh.lamp.map((x, i) => x - sh.F[i]) : [0, 0, 1], dl = Math.hypot(...dir);
    return {
      cam: c.slice(), view: v.slice(), time, calm: k ? 1 : 0.35, glow, glowPos: [form && form.pile ? landX : gy < -0.1 ? ladle.lx : impX, gy + 0.03, 0.02], glowUv: [uvX(impX), uvY(0.06), glow], ladle: spoon, heat, melt: 1, fire, show: water, nDrops: app.nDrops,
      M: body ? LL.quat.inv(body.q) : ONE, C: body ? body.C : ZERO, pos: pos.slice(), slide: body ? form.Y : 0, rad: body ? body.R : 0, wall, floor: form ? form.floor : floor, // pagriežot telefonu, dibens paliek, kur bija, līdz nākamajam lējumam
      candle: candle * (1 + 0.05 * k * Math.sin(t * 9.1) * Math.sin(t * 3.7)), candleDir: dir.map((x) => x / dl), lamp: [...lamp, len * len * len / l[2]], shArea: a,
    };
  }

  const card = new LL.Card((w, h, use) => {
    // Tas pats izstādes skats kartītes malu attiecībā: forma tajā leņķī, kādā cilvēks to atstājis, un tās ēna.
    const L = cardLayout(), s = scene(L.view.slice(0, 4), L.view.slice(4, 7), null, L, L.F, L.view[7]);
    s.nDrops = 0; s.glow = 0;
    R.snapshot(w, h, s, use);
    draw();
  });
  // Bildē ir cilvēka atbilde; kamēr tās nav, jautājums, uz kuru var atbildēt bildes saņēmējs. Teksts no lapas nekur netiek sūtīts.
  const quote = () => {
    const said = answer.value.replace(/\s+/g, ' ').trim().replace(/^(es )?(ēnā )?redzu /i, '');
    return said ? 'Ēnā redzu ' + said : $('laime').textContent.trim();
  };
  answer.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); /* citādi tas pats spiediens nospiež arī pogu */ if (coarse) answer.blur(); else $('dalities').focus({ preventScroll: true }); } });
  // Telefona tastatūra aizsedz ekrāna apakšu, un pārlūks lapu pabīda uz augšu. Ainu atbīdām atpakaļ, un lauks uz rakstīšanas laiku ieņem skaņas pogas vietu augšā (.raksta failā laime.css).
  // Pie tastatūras to nelikt: iPhone virs tās ir vēl adreses un bultiņu joslas, ko pārlūka paziņotais augstums neatņem, un lauks tur pazuda (2026-12-24).
  // Vietu nemērīt: iPhone lapu saspiež tikai pēc paziņojuma, un pēc vecā mēra lauks aizbrauca virs ekrāna.
  const vv = window.visualViewport;
  function lift() {
    const on = coarse && document.activeElement === answer && vv.scale < 1.05;
    page.style.translate = on ? `0 ${vv.offsetTop}px` : '';
    if (on !== root.classList.contains('raksta')) { root.classList.toggle('raksta', on); if (app.state === 'done') arrange(); } // virsraksts pabīdās, aina tam līdzi
  }
  if (vv) { for (const n of ['resize', 'scroll']) vv.addEventListener(n, lift); for (const n of ['focus', 'blur']) answer.addEventListener(n, lift); }
  function frame4(f) {
    format = f;
    $('ierakstam').setAttribute('aria-pressed', f === 'post'); $('stastam').setAttribute('aria-pressed', f === 'story');
    $('kadrs').style.setProperty('--a', LL.FORMATS[f].w / LL.FORMATS[f].h);
    card.preview($('kadra-teksts'), f, quote());
    arrange();
  }
  $('dalities').addEventListener('click', () => { if (app.state === 'done') { set('foto'); frame4(format); $('uznemt').focus({ preventScroll: true }); } });
  $('ierakstam').addEventListener('click', () => frame4('post'));
  $('stastam').addEventListener('click', () => frame4('story'));
  const back = () => { set('done'); arrange(); $('dalities').focus({ preventScroll: true }); };
  $('atpakal').addEventListener('click', back);
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && app.state === 'foto' && !$('kartite').open) back(); });
  $('uznemt').addEventListener('click', () => {
    if (lost) return;
    if (Math.hypot(...body.w) > 0.02) { body.w = [0, 0, 0]; arrange(); } // vēl griezās: kadrs tam leņķim, kāds ir tagad
    card.open(quote(), format, () => app.state === 'foto');
    const k = $('kadrs'); k.classList.remove('zibsnis'); void k.offsetWidth; k.classList.add('zibsnis');
  });

  // Pēc lējuma viens padoms: to, ko cilvēks vēl nav mēģinājis.
  const HINT = 'Turi un lej. Velc, lai kustinātu kausiņu';
  const TIPS = { augstu: 'Pamēģini lejot vilkt uz augšu', kustiba: 'Pamēģini lejot vilkt uz sāniem', pauzes: 'Pamēģini liet ar pauzēm', zemu: 'Pamēģini lejot vilkt uz leju, līdz ūdenim', viss: 'Pamēģini izliet visu kausiņu' };
  // Vispirms norāde, ka alvu var pagriezt; kad tas izdarīts, padoms nākamajam lējumam.
  const TURN = 'Velc, lai pagrieztu alvu';
  let turned = 0, tip = '';
  const hint = () => { $('padoms').textContent = turned < 0.5 ? TURN : tip; };
  function turn(a) { if (turned < 0.5) { turned += a; hint(); } }
  function advise() {
    const h = form.how;
    if (h.high > 0.65) tried.add('augstu');
    if (h.high < 0.32) tried.add('zemu');
    if (ladle.most > 0.2) tried.add('kustiba');
    if (h.pulses > 1) tried.add('pauzes');
    if (ladle.empty) tried.add('viss');
    const k = Object.keys(TIPS).find((x) => !tried.has(x));
    tip = k ? TIPS[k] : ''; hint();
    $('ka').textContent = k ? TIPS[k] : HINT;
  }

  // ------------------------------------------------------------ kvalitāte: krīt izšķirtspēja, nevis kustība
  const stats = (app.stats = { ms: [], gpu: [], scale: () => R.scale, log: false });
  let timer = gl.getExtension('EXT_disjoint_timer_query_webgl2');
  let queries = [], limit = 1, slow = 0, quick = 0, avg = 16, gpuAvg = 0;
  let run = 0, runN = 0, before = 0, duds = 0, from = 1, capped = 0; // vidējais kadrs kopš pēdējās maiņas; vai mazāka izšķirtspēja vispār palīdz
  let calmT = 0, tries = 2, trial = null, stage0 = ''; // mēģinājums atdot asumu
  function adapt(ms) {
    if (ms > 1000) return; // cilne bija paslēpta
    ms = Math.min(ms, 120);
    avg += (ms - avg) * 0.06;
    if (++runN > 6) run += ms;
    // Viena aizķeršanās nedrīkst atstāt attēlu neasu uz visiem laikiem: mierīgā brīdī pamēģina asāku un patur, ja kadri nekļūst garāki.
    if (app.state !== stage0) { stage0 = app.state; tries = 2; calmT = 0; }
    if (trial) {
      if (runN < 26) return;
      const mean = run / (runN - 6), ok = mean < trial.avg * 1.12;
      if (ok) { limit = Math.max(limit, R.scale); tries = 2; if (mean > 19) capped = mean; } else { tries--; limit = trial.scale; R.setScale(trial.scale); }
      avg = ok ? mean : trial.avg; trial = null; calmT = before = duds = slow = run = runN = 0;
      return;
    }
    calmT = !timer && R.scale < 0.99 && tries > 0 && !drag && (app.state === 'idle' || app.state === 'done') ? calmT + ms : 0;
    if (calmT > 1500 && (slow <= 0 || R.scale <= 0.42)) { trial = { scale: R.scale, avg }; R.setScale(Math.min(1, R.scale * 1.6)); run = runN = 0; return; }
    if (avg < capped * 0.8) capped = 0;
    if (avg > Math.max(19.5, capped * 1.2) && (!timer || gpuAvg > 11 || !gpuAvg)) slow += ms; else slow = 0;
    if (avg < 18 && (!timer || (gpuAvg && gpuAvg < 8.5))) quick++; else quick = 0;
    if (slow > 400 && R.scale > 0.42) {
      const mean = runN > 6 ? run / (runN - 6) : ms;
      if (before && mean > before * 0.9) duds++; else { duds = 0; from = R.scale; }
      // Divreiz samazināts bez ieguvuma: kadrus ierobežo pats telefons (enerģijas taupīšana, 30 Hz), tāpēc asumu atdod.
      if (duds > 1) { capped = mean; limit = from; before = duds = 0; R.setScale(from); }
      else { before = mean; if (!timer) limit = R.scale * 0.95; R.setScale(Math.max(0.42, R.scale * (avg > 28 ? 0.72 : 0.86))); }
      slow = -330; avg = capped || 17; run = runN = 0;
    }
    // Telefonā videokartes laiku parasti nevar izmērīt, tāpēc asums atgriežas pa solim, bet ne līdz līmenim, kurā jau aizķērās.
    if (quick > 90 && R.scale < limit && (app.state === 'idle' || (app.state === 'done' && !drag))) { R.setScale(Math.min(limit, R.scale * 1.12)); quick = 0; }
  }
  function pollGpu() {
    while (queries.length && gl.getQueryParameter(queries[0], gl.QUERY_RESULT_AVAILABLE)) {
      const q = queries.shift(), bad = gl.getParameter(timer.GPU_DISJOINT_EXT);
      if (!bad) { const v = gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6; gpuAvg += (v - gpuAvg) * (gpuAvg ? 0.1 : 1); if (stats.log) stats.gpu.push([app.state, v]); }
      gl.deleteQuery(q);
    }
  }

  let last = 0, raf = 0;
  const next = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(frame); }; // vienmēr tikai viena cilpa
  function frame(now) {
    if (app.manual || lost) return;
    const ms = last ? now - last : 16.7; last = now;
    const cpu0 = performance.now();
    let q = null;
    if (timer && queries.length < 5) { q = gl.createQuery(); gl.beginQuery(timer.TIME_ELAPSED_EXT, q); }
    step(clamp(ms / 1000, 0.004, 1 / 15)); // līdz 15 kadriem sekundē liešana notiek īstajā laikā
    draw();
    if (q) { gl.endQuery(timer.TIME_ELAPSED_EXT); queries.push(q); }
    if (timer) pollGpu();
    if (stats.log) stats.ms.push([app.state, ms, performance.now() - cpu0]);
    adapt(ms);
    next();
  }

  app.tick = (dt, n) => { for (let i = 0; i < (n || 1); i++) step(dt); draw(); };
  app.press = press; app.release = release; app.aim = (x, y) => { aimX = x; if (y !== undefined) aimY = y; };
  app.resume = () => { app.manual = false; last = 0; next(); };

  let laid = '';
  function relay() {
    const was = narrow;
    layout(); measure(); laid = pageW() + 'x' + pageH();
    if (form && was !== narrow && app.state === 'idle') fresh();
  }
  addEventListener('resize', relay);
  new ResizeObserver(() => { if (laid && laid !== pageW() + 'x' + pageH() && !lost) relay(); }).observe(page); // tastatūra lapu mēdz saspiest jau pēc resize
  // Telefons fonā mēdz atņemt lapai grafiku (piemēram, kamēr sūta bildi). Forma dzīvo atmiņā, tāpēc zīmētāju uztaisa no jauna un laime paliek.
  let lost = false, giveUp = 0;
  const waitBack = () => { clearTimeout(giveUp); giveUp = setTimeout(() => location.reload(), 5000); }; // ja grafika neatgriežas
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); lost = true; up(); if (!document.hidden) waitBack(); });
  canvas.addEventListener('webglcontextrestored', () => {
    clearTimeout(giveUp);
    if (!root.dataset.ready) { location.reload(); return; }
    const scale = R.scale;
    LL.makeGL(canvas); timer = gl.getExtension('EXT_disjoint_timer_query_webgl2'); queries = [];
    R = app.R = new LL.Renderer(canvas, gl, tier); R.scale = scale;
    (function wait() {
      if (!R.ready()) { setTimeout(wait, 50); return; }
      layout(); R.allocVolume(form); R.updateVolume(form);
      lost = false; last = 0; next();
    })();
  });
  document.addEventListener('visibilitychange', () => {
    sound.sleep(document.hidden);
    if (document.hidden) { up(); clearTimeout(giveUp); } else if (lost && gl.isContextLost()) waitBack();
  });
  drops = []; mist = []; sources = [];
  layout();
  const s0 = params.get('merogs'); if (s0) R.setScale(clamp(Number(s0) || 1, 0.3, 1));
  measure(); laid = pageW() + 'x' + pageH();
  if (document.fonts) document.fonts.ready.then(measure);
  const t0 = performance.now();
  const manual = params.has('solis'), HEAT = 2.6;
  let warmT = 0, warmLast = 0, prepared = false;
  // Telefonā liesmu iededz pieskāriens: tas atļauj skaņu jau pirmajai liešanai, un ēnotāji tikmēr kompilējas.
  let lit = manual || !coarse;
  // Aicinājums parādās reizē ar kausiņu, nevis tumsā, kamēr telefons vēl gatavo pirmo kadru.
  let warmN = 0;
  const invite = () => { if (warmN > 2) $('ka').textContent = lit ? 'Alva kūst…' : 'Pieskaries, lai iedegtu uguni'; };
  function ignite() { lit = true; invite(); }
  // Kamēr lielais ēnotājs kompilējas fonā, uz liesmas kūst alva. Ielāde un stāsts beidzas reizē.
  function warm(now) {
    const dt = clamp(warmLast ? (now - warmLast) / 1000 : 0.016, 0.004, 0.05); warmLast = now;
    try {
      const all = R.ready();
      if (lit) warmT += dt;
      time += dt;
      if (all && !prepared && (!lit || warmT > HEAT * 0.3) && R.warmUp()) { prepared = true; const spoon = ladle; fresh(true); ladle = app.ladle = spoon; step(1 / 240); set('heat'); water = 0; draw(); R.histOk = false; sound.prepare(); }
      // bez gatavas ainas uzkaršana palēninās pie 88 %, nevis apstājas
      const goal = warmT / HEAT; if (lit) heat = prepared ? Math.min(1, Math.max(heat + dt / HEAT, 0)) : Math.min(goal, 0.88 + 0.08 * (1 - Math.exp(-(goal - 0.88))));
      fire = Math.min(1, warmT / 0.5) * (still.matches ? 0.8 : 0.93 + 0.07 * Math.sin(time * 13));
      ladle.step(dt, [0, 0.44 + (top - 0.68) * 0.5], false, true);
      if (prepared && heat >= 1) { // gatavs: liesma dziest, iznirst ūdens
        water = 0; ready(); return;
      }
      look.snap(aimView());
      const m = clamp((heat - 0.16) / 0.72, 0, 1);
      R.drawWarm(Object.assign(scene(view, cam, ladle, null, [0, 0, 0], 2.6), { heat: clamp((heat - 0.1) / 0.85, 0, 1), melt: m, fire, warm: true }));
      if (++warmN === 3) { root.dataset.warm = '1'; invite(); }
    } catch (e) { root.dataset.state = 'error'; console.error(e); return; }
    requestAnimationFrame(warm);
  }
  function ready() {
    heat = 1; last = 0; set('idle');
    $('ka').textContent = HINT;
    app.boot = performance.now() - t0; root.dataset.warm = root.dataset.ready = '1';
    if (held) begin();
    if (manual) app.manual = true; else next();
  }
  (function boot() {
    const need = manual ? undefined : ['ladle', 'flame', 'down', 'up', 'post', 'taa'];
    if (!R.ready(need)) { setTimeout(boot, 20); return; }
    if (!manual) {
      app.state = 'heat'; heat = 0; aimX = 0; aimY = 0.5; impX = 0; glow = 0; ladle = app.ladle = new LL.Ladle(0, 0.44 + (top - 0.68) * 0.5);
      requestAnimationFrame(warm); return;
    }
    try { fresh(); step(1 / 60); draw(); } catch (e) { root.dataset.state = 'error'; console.error(e); return; }
    sound.prepare(); ready();
  })();
})();
