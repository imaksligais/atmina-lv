// Formas skelets: plēves, zari, tiltiņi un lodītes, kas aug, kamēr plūst metāls.
// Tikai aprēķini, bez WebGL. Rezultāts ir mezglu tabula un saraksti, ko pārzīmē 3D laukā.
(function () {
  'use strict';
  const LL = (window.LL = window.LL || {});

  const MAX_NODES = 6144, MAX_QUADS = 3072, MAX_CAPS = 2800;
  const PATH = 40;
  const PACE = 2.1;
  const FALL = 3.4; // palēnināta gravitācija, tā pati, kas strūklai un pilieniem

  const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
  const mix = (a, b, t) => a + (b - a) * t;
  const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

  // Rāvieni: metāls izšaujas, apstājas un izšaujas atkal. Katram zaram savs ritms (T, sekundes); vidējais ātrums paliek tas pats, tāpēc forma izaug tikpat liela.
  // beat atdod, cik no ritma jau pagājis; starpība starp diviem kadriem ir precīza arī lēnā telefonā.
  const REST = 0.06, FROM = 0.45; // cik strauji aug pauzē un kurā ritma daļā sākas rāviens
  const beat = (t, T) => { const x = t / T + FROM, n = Math.floor(x); return T * (n + REST * (x - n) + (1 - REST) * smooth(FROM, 1, x - n)); };
  const rhythm = (g) => 0.36 + 0.28 * (0.5 + 0.5 * Math.sin(g * 7.3)); // no zara paša skaitļa, lai formas nejaušību secība nemainās

  const add = (a, b, k) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const norm = (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const turn = (v, k, a) => { // pagriež v ap asi k
    const c = Math.cos(a), s = Math.sin(a), d = dot(k, v) * (1 - c), x = cross(k, v);
    return [v[0] * c + x[0] * s + k[0] * d, v[1] * c + x[1] * s + k[1] * d, v[2] * c + x[2] * s + k[2] * d];
  };

  // Platuma profils gar zaru: q = 0 pie ietekas, 1 galā.
  const PROFILE = {
    veil: (q) => mix(0.34, 1, smooth(0, 0.32, q)) * (1 - 0.9 * smooth(0.34, 1, q)),
    fan: (q) => 0.1 + 0.2 * (1 - smooth(0, 0.25, q)) + 0.9 * smooth(0.42, 0.97, q),
    arm: (q) => (0.75 + 0.45 * Math.sin(q * 9.0)) * (1 - 0.75 * smooth(0.45, 1, q)),
    spike: (q) => (1.9 - 1.6 * smooth(0, 0.3, q) + 0.4 * Math.sin(q * 11)) * (1 - 0.8 * q),
    ribbon: (q) => smooth(0, 0.12, q) * (1 - 0.7 * smooth(0.8, 1, q)),
    leaf: (q) => 0.1 + 0.95 * Math.pow(Math.sin(Math.PI * Math.min(1, 0.06 + q * 0.86)), 0.8),
  };

  // Dzimtas: kā alva ūdenī sastingst īstenībā. Sēkla nosaka dzimtu, tāpēc viena sēkla vienmēr dod to pašu formu.
  // first: kas izaug vispirms; w: ko pieliek pēc tam; max: cik zaru; lump: kunkuļi (veids, skaits, apjoms).
  const RECIPES = {
    mezgine: { first: ['veil', 'arm', 'veil'], w: { veil: 1.1, fan: 1.0, arm: 1.2 }, max: 14 },
    suklis: { first: ['arm'], w: { arm: 1, veil: 0.4 }, max: 3, slow: 3, scale: 0.7, lump: [['pore', 170, [0.95, 0.46, 0.44]], ['crumb', 60, [1.0, 0.55, 0.5]]] },
    lastekas: { first: ['veil', 'veil', 'arm'], w: { veil: 1.5, arm: 1 }, max: 9, slow: 1.3, hang: 1 },
    korallis: { first: ['arm', 'arm'], w: { arm: 1 }, max: 7, slow: 1.8, scale: 0.8, tree: 1, lump: [['crumb', 22, [0.2, 0.2, 0.2]]] },
    lapa: { first: ['leaf', 'leaf'], w: { leaf: 1.5, fan: 1.1, arm: 0.35 }, max: 7, slow: 1.9, twigs: 0.4 },
    putas: { first: ['arm'], w: { arm: 1, spike: 0.6 }, max: 5, slow: 2.4, scale: 0.8, lump: [['shell', 78, [0.82, 0.48, 0.44]], ['crumb', 60, [0.9, 0.52, 0.46]]] },
    lente: { first: ['ribbon', 'ribbon'], w: { ribbon: 3, arm: 0.5 }, max: 8, slow: 1.7, twigs: 0.35 },
  };
  // Aprises: bez tām katra forma ir viens apaļš kamols ar zariem uz visām pusēm. x, y: cik zari stiepjas sānis un lejup; two: divi gabali ar šauru vidu.
  const ENV = {
    kamols: { name: 'kamols', x: 1, y: 1, L: 1, two: 0, lump: [1, 1, 1] },
    slaids: { name: 'slaids', x: 1.7, y: 0.32, L: 1.4, two: 0, lump: [1.2, 0.5, 0.7] },
    stavs: { name: 'stavs', x: 0.26, y: 2.6, L: 1.3, two: 0, lump: [0.5, 1.25, 0.6] },
    divi: { name: 'divi', x: 0.9, y: 1, L: 0.68, two: 1, lump: [0.62, 0.7, 0.7] },
  };
  const KINDS = Object.keys(RECIPES);
  const PLAIN = KINDS.filter((k) => k !== 'suklis' && k !== 'putas'); // kunkuļus nejauši nepiejauc: citādi puse ēnu ir kunkulis ar zariem

  class Form {
    constructor(seed, narrow, floor) {
      this.floor = floor; this.Y = floor + 0.05; // Y: cik augstu virs dibena ir ieteka
      this.seed = seed;
      this.narrow = narrow;
      this.r = LL.rng(seed);
      const r = this.r;
      // Kaste, kurā forma drīkst augt. Šaurā ekrānā tā ir šaurāka un dziļāka.
      this.min = narrow ? [-0.92, -1.42, -0.6] : [-1.44, -1.04, -0.56];
      this.max = narrow ? [0.92, 0.46, 0.6] : [1.44, 0.44, 0.56];
      this.lo = this.min; this.min = [this.lo[0], floor - 0.07, this.lo[2]]; // lo: kur forma aug pati; min..max: 3D lauka kaste no dibena līdz šļakatai
      this.kind = KINDS[seed % KINDS.length];
      this.rc = RECIPES[this.kind];
      this.second = null; this.lumps = []; this.spread = 0.1; this.how = { high: 0.5, speed: 0, pulses: 1 };
      this.holes = 0.75 + r() * 0.35;
      this.holeSize = 0.12 + r() * 0.07;
      this.depth = r();                 // 0 = plati pa virsmu, 1 = dziļi lejup
      this.lean = (r() - 0.5) * 1.3;    // uz kuru pusi forma sveras
      this.side = r() < 0.5 ? -1 : 1;
      const e = this.re = LL.rng(seed ^ 0x1b873593); this.r2 = LL.rng(seed ^ 0x52dce729); this.env = ENV.kamols; // savs nejaušību avots, lai pārējās sēklas īpašības paliek
      this.sag = 0; this.sagTo = 0; this.push = 0; this.pushTo = 0; this.nextSlump = 0.75 + 0.5 * e();
      this.lid = 0.03; // sastingstošais paliek zem ūdens; virs tā ir tikai šķidra šļakata
      this.pops = []; // zari, kas tikko izšāvušies: gala mezgls un spēks
      this.shed = []; // pilieni, ko šļakata tikko nometusi
      const t = LL.rng(seed ^ 0x2545f491); this.kick = t; this.lie = (t() < 0.5 ? -1 : 1) * (0.14 + 0.34 * t()); this.tilt = 0; this.tv = 0; // guļ slīpi un sašūpojas no katras porcijas
      this.splash = []; this.rs = LL.rng(seed ^ 0x5bd1e995); this.nextSplash = 0;
      this.limbs = []; this.twigs = []; this.bridges = [];
      this.time = 0; this.poured = 0; this.nextLimb = 0.02; this.nextBridge = 1.5;
      this.fluid = 1; this.pourGlow = 0;
      this.nodes = new Float32Array(MAX_NODES * 12);
      this.quads = new Uint16Array(MAX_QUADS * 4);
      this.caps = new Uint16Array(MAX_CAPS * 2);
      this.nNodes = this.nQuads = this.nCaps = 0;
      this.alive = true;
    }

    // Dzimtu izvēlas lējums: augstums, rokas ātrums un pauzes. Mierīgi lejot no vidus, paliek sēklas dzimta.
    choose(base, r = this.r) {
      const { high, speed, pulses } = this.how, w = {};
      const put = (k, x) => { w[k] = (w[k] || 0) + x; };
      // sēklas dzimta (svars 14 zemāk) paliek galvenā, citādi, lejot no augšas, vienmēr sanāktu sūklis
      put('suklis', 5 * smooth(0.6, 0.95, high)); put('putas', 2 * smooth(0.6, 0.95, high));
      put('lapa', 5 * smooth(0.4, 0.05, high)); put('lente', 2 * smooth(0.4, 0.05, high));
      put('mezgine', 5 * smooth(0.16, 0.42, speed)); put('lente', 3 * smooth(0.16, 0.42, speed)); put('korallis', 3 * smooth(0.16, 0.42, speed));
      if (pulses > 1) { put('lastekas', 4 * (pulses - 1)); put('putas', 2.5 * (pulses - 1)); }
      const e = Object.entries(w), hand = e.reduce((a, b) => a + b[1], 0), cap = Math.min(1, 6 / (hand || 1)); // vairāk paužu nedrīkst atkal nozīmēt vienu un to pašu dzimtu
      if (base) e.push([base, 14]);
      let x = r() * e.reduce((a, b, i) => a + (b[1] *= base && i === e.length - 1 ? 1 : cap), 0);
      for (const [k, v] of e) if (v > 0 && (x -= v) <= 0) return k;
      return base || 'mezgine';
    }
    // Aprises izvēlas roka: kustinot stiepjas garumā vai sadalās, ar pauzēm krājas stāvus, no augšas izšķīst divos gabalos, zemu izplūst.
    outline() {
      const { high, speed, pulses } = this.how, e = this.re, move = smooth(0.16, 0.42, speed), stop = pulses > 1 ? 1 : 0, top = smooth(0.6, 0.95, high), low = smooth(0.4, 0.05, high);
      const w = { kamols: 0.7, slaids: 1 + 2.4 * move + 1.6 * low, stavs: 1 + 2.8 * stop, divi: 1 + 1.8 * top + 1.2 * move };
      let x = e() * Object.values(w).reduce((a, b) => a + b, 0), k = 'kamols';
      for (const n in w) { k = n; if ((x -= w[n]) < 0) break; }
      this.env = Object.assign({}, ENV[k], { dir: e() < 0.5 ? -1 : 1 });
      if (this.env.two) this.env.two = (this.narrow ? 0.4 : 0.58) + 0.18 * e();
    }
    addLumps(rc, part) {
      const r = this.r;
      const e = this.env, grow = (l, k, size, at) => { const m = this.makeLump(l[0], Math.round(l[1] * part * k * (0.75 + r() * 0.5)), size); m.pair = at; this.lumps.push(m); };
      for (const l of rc.lump || []) {
        const E = l[2];
        const M = (k) => E.map((x, i) => x * e.lump[i] * k);
        if (e.two) { grow(l, 0.6, M(1), 0); grow(l, 0.28, M(0.72), 1); } else grow(l, e.name === 'kamols' ? 1 : 0.62, M(1), 0);
      }
    }

    // Mīksti notur punktu kastē, lai nekas netiek nogriezts ar taisnu malu.
    fit(p, m) {
      for (let k = 0; k < 3; k++) {
        const lo = this.lo[k] + m, hi = (k === 1 ? this.lid : this.max[k]) - m, c = (lo + hi) / 2, h = (hi - lo) / 2;
        const x = (p[k] - c) / h, a = Math.abs(x);
        if (a > 0.72) p[k] = c + Math.sign(x) * h * (0.72 + 0.28 * Math.tanh((a - 0.72) / 0.28));
      }
      return p;
    }

    // Šļakata: metāla vainags ap ieteku. Katrs tā pirksts lido pa savu līkni un augstākajā punktā nomet pilienu.
    addSplash(ix, power) {
      const r = this.rs, n = 11 + (r() * 5 | 0), ph = r() * 6.28, up = Math.sqrt(power), rays = [];
      for (let i = 0; i < n; i++) {
        const lobe = 0.7 + 0.3 * Math.sin((i / n) * 12.57 + ph); // vienā pusē augstāks, otrā zemāks
        rays.push({ a: ((i + (r() - 0.5) * 0.7) / n) * 6.283, v: (0.62 + 0.5 * r()) * lobe * up, o: (0.34 + 0.3 * r()) * up, tall: r() < 0.6 ? 1.12 + 0.3 * r() : 0, bead: 0.0105 + r() * r() * 0.013, shed: false });
      }
      this.splash.push({ x: ix, t: 0, rays, life: (2 * 1.12 * up) / FALL, g: r() * 60 });
    }
    growSplash(c) {
      const t = c.t, n = c.rays.length, J = 3, base = this.nNodes, k = t / c.life, tear = smooth(0.12, 0.5, k), film = 1 - 0.8 * smooth(0.18, 0.62, k), at = (b, age, v) => {
        const R = 0.04 + 0.05 * Math.min(1, t * 6) + b.o * age;
        return [clamp(c.x + Math.cos(b.a) * R, this.min[0] + 0.05, this.max[0] - 0.05), Math.min(this.max[1] - 0.05, v * age - 0.5 * FALL * age * age - 0.012), Math.sin(b.a) * R * 0.8];
      };
      const hot = (q) => clamp(0.95 - 0.55 * q - 0.5 * k, 0, 1);
      for (let i = 0; i <= n; i++) { // plāna plēve; augšmala ir metāls, kas izsviests pirmais
        const b = c.rays[i % n];
        for (let j = 0; j <= J; j++) {
          const q = j / J, p = at(b, t * q * film, b.v * (0.45 + 0.55 * q)); // plēve saplok ātrāk par pirkstiem
          this.node(p, 0.0105 * (1 - 0.45 * k), (i / n) * 0.7 - 0.35, q, 0.12, hot(q), 0.0065 * (1 - 0.5 * k), tear, 0.16, c.g);
        }
      }
      if (k < 0.62) for (let i = 0; i < n; i++) for (let j = 0; j < J; j++) {
        if (this.nQuads >= MAX_QUADS) return;
        const a = base + i * (J + 1) + j, o = this.nQuads++ * 4;
        this.quads[o] = a; this.quads[o + 1] = a + J + 1; this.quads[o + 2] = a + J + 2; this.quads[o + 3] = a + 1;
      }
      for (let i = 0; i < n; i++) {
        const b = c.rays[i];
        if (!b.tall || b.shed) continue;
        const p = at(b, t, b.v * b.tall), root = base + i * (J + 1) + J;
        const rise = b.v * b.tall - FALL * t;
        if (rise < 0 || k > 0.36) { // piliens atraujas augstākajā punktā vai tad, kad plēve sāk sakrist: citādi viens garš pirksts paliktu stāvam
          b.shed = true; this.shed.push([p, [Math.cos(b.a) * b.o, Math.max(0, rise), Math.sin(b.a) * b.o * 0.8], b.bead, hot(1)]);
          continue;
        }
        const e = this.node(p, b.bead * 0.55, 0, 1, 0, hot(1), 0, 0, 0, c.g), d = this.node(p, b.bead, 0, 1, 0, hot(1), 0, 0, 0, c.g);
        this.cap(root, e); this.cap(d, d);
      }
    }

    addLimb(ix) {
      const r = this.r, n = this.limbs.length;
      const rc = this.second && r() < 0.6 ? this.second : this.rc;
      let kind = rc === this.rc && rc.first[n];
      if (!kind) {
        const e = Object.entries(rc.w);
        let x = r() * e.reduce((a, b) => a + b[1], 0);
        for (const [k, w] of e) { kind = k; if ((x -= w) < 0) break; }
      }
      const e = this.env, far = e.name === 'slaids' && this.re() < 0.78;
      this.side = far ? e.dir : -this.side;
      const sx = this.side * (r() < 0.14 ? -1 : 1);
      // Zari pārsvarā iet uz sāniem, dziļums dod telpu.
      const az = (r() - 0.5) * 1.9;
      let dir = [(sx * Math.cos(az) * 1.15 + this.lean * 0.5) * e.x, 0, Math.sin(az) * (e.name === 'kamols' ? 0.62 : 0.42)];
      let L, W, down, kp, web, rim, I, J, roll, cup, ruffle, end, wild = 1, tw = 1.5;
      if (kind === 'veil') {
        L = 0.8 + r() * 0.6; W = 0.13 + r() * 0.14; down = 0.3 + r() * 0.9 + this.depth * 0.7; kp = (r() - 0.35) * 1.5;
        web = 0.0075; rim = 0.0155; I = 8; J = 14; roll = 1.0; cup = 0.5 + r() * 0.7; ruffle = 0.04; end = 0.1;
      } else if (kind === 'fan') {
        L = 0.95 + r() * 0.6; W = 0.22 + r() * 0.15; down = 0.1 + r() * 0.65 + this.depth * 0.45; kp = (r() - 0.6) * 1.4;
        web = 0.0075; rim = 0.0125; I = 10; J = 15; roll = 0.6; cup = 0.5 + r() * 0.7; ruffle = 0.04; end = 0.17;
      } else if (kind === 'arm') {
        L = 1.1 + r() * 0.7; W = 0.03 + r() * 0.055; down = 0.15 + r() * 1.1 + this.depth * 0.8; kp = 0.5 + r() * 1.9;
        web = 0.010; rim = 0.0165; I = 3; J = 16; roll = 1.2; cup = 0.4; ruffle = 0.008; end = 0;
        if (rc.tree) { L *= 0.8; rim = 0.02; down += r() * 1.2; }
      } else if (kind === 'spike') {
        L = 0.12 + Math.pow(r(), 1.7) * 0.92; W = 0.004 + r() * r() * 0.03; down = 2.2 + r() * 7; kp = (r() - 0.5) * 0.7;
        web = 0.011; rim = 0.0095 + r() * r() * 0.014; I = 2; J = 10; roll = 3; cup = 0.6; ruffle = 0.007; end = 0; wild = 0.42;
      } else if (kind === 'ribbon') {
        L = 1.5 + r() * 0.9; W = 0.05 + r() * 0.055; down = 0.2 + r() * 1.3; kp = (r() < 0.75 ? 1 : -0.4) * (2.2 + r() * 4.2);
        web = 0.0105; rim = 0.0145; I = 4; J = 28; roll = 1.5; cup = 0.5; ruffle = 0.006; end = 0; tw = 9; wild = 0.7;
      } else if (kind === 'leaf') {
        L = 0.85 + r() * 0.45; W = 0.24 + r() * 0.16; down = 0.1 + r() * 1.1; kp = (r() - 0.3) * 2.4;
        web = 0.0105; rim = 0.0165; I = 10; J = 16; roll = 0.8; cup = 0.7 + r() * 1.1; ruffle = 0.05; end = 0.03;
      }
      // Roka pieliek savu: zemu lietas plēves ir platākas, no augšas zari sadalās vairāk.
      const low = smooth(0.4, 0.05, this.how.high), tall = smooth(0.6, 0.95, this.how.high);
      down *= e.y; L *= e.name === 'slaids' && !far ? 0.5 : e.L; W *= 1 + 0.35 * low;
      if (rc.lump && !rc.tree && e.name !== 'kamols') L *= 1.45; // porainam kunkulim garāki zari: no tiem ēnā rodas rokas, kājas un astes
      if (e.y > 1) kp *= 0.3;
      if (rc.hang) { down = 0.05 + r() * 0.22; kp = (r() - 0.4) * 0.5; wild = 0.5; L *= 0.9; } // plāna kārta gar virsmu, no kuras karājas lāstekas
      L *= (rc.scale || 1) * (kind === 'spike' ? 1 : 0.84); kp *= 1.2;
      if (this.narrow) { L *= 0.95; if (!rc.hang) down = down * 1.7 + 0.25; }
      dir = norm([dir[0], -down, dir[2]]);

      // Ceļš ar rāmi: P punkts, T virziens, S sāni, N plēves normāle.
      const P = [], T = [], S = [], N = [];
      const off = (r() - 0.5) * 2 * this.spread * (kind === 'spike' ? 1 : 0.6);
      const pair = e.two && (n % 3 === 2 || n > 6 || (rc.lump && n === 1)) ? e.dir * e.two : 0; // otrā gabala ieteka; dzīsla starp ietekām tos satur kopā
      let p = [ix + off + pair + dir[0] * 0.03, -0.05 - r() * (kind === 'spike' ? 0.13 : 0.07), dir[2] * 0.05 + (kind === 'spike' ? (r() - 0.5) * 0.34 : 0)];
      let s = cross(dir, [0, 0, 1]);
      if (Math.hypot(s[0], s[1], s[2]) < 0.2) s = [1, 0, 0];
      s = turn(norm(s), dir, (r() - 0.5) * 2 * roll);
      const yaw = (r() - 0.5) * 2.2 * wild, yaw2 = (r() - 0.5) * 3.2 * wild, wob = r() * 6.28, twist = (r() - 0.5) * tw, ds = L / PATH;
      for (let k = 0; k <= PATH; k++) {
        const q = k / PATH;
        P.push(this.fit(p.slice(), 0.07)); T.push(dir); S.push(s); N.push(norm(cross(s, dir)));
        // Lejupejošs zars pakāpeniski izlīdzinās un uzliecas uz augšu.
        const flat = norm(cross([0, 1, 0], dir));
        const pitch = -(kp * mix(0.4, 1.5, q) + 0.7 * wild * Math.sin(q * 7 + wob)) / PATH;
        const yw = (yaw + yaw2 * Math.sin(q * 5 + wob)) / PATH;
        const f = (v) => turn(turn(v, flat, pitch), [0, 1, 0], yw);
        dir = norm(f(dir)); s = f(s);
        s = norm(add(s, dir, -dot(s, dir)));
        s = turn(s, dir, twist / PATH);
        p = add(p, dir, ds);
      }
      const limb = {
        kind, rc, L, W, P, T, S, N, I, J, web, rim, cup, ruffle, end,
        p: 0, speed: (0.5 + r() * 0.3) / Math.pow(L, 0.4), front: 0, born: this.time, beat: 0, mark: 0, heat: 1, fluid: 1,
        hole: kind === 'arm' ? 0.35 : kind === 'spike' || kind === 'ribbon' ? 0 : kind === 'leaf' ? (r() < 0.35 ? 0.45 : 0) : kind === 'fan' ? this.holes * (r() < 0.45 ? 0.75 : 0.2) : this.holes,
        g: r() * 60, ph: r() * 6.28, ruf: 4 + r() * 4, sc: 5 + r() * 5, twigs: 0, base: 0,
        twigMax: kind === 'spike' ? (r() < 0.3 ? 1 : 0) : kind === 'ribbon' || kind === 'leaf' ? (r() * 4 | 0) : kind === 'arm' ? 5 + (r() * 4 | 0) : kind === 'fan' ? 2 : 3 + (r() * 3 | 0),
      };
      limb.twigMax = Math.round(limb.twigMax * (rc.twigs || 1) * (1 + 0.45 * tall));
      if (rc.hang) limb.twigMax = 9 + (r() * 6 | 0);
      limb.twigAt = [];
      for (let i = 0; i < limb.twigMax; i++) {
        limb.twigAt.push(rc.hang ? 0.12 + 0.86 * (i + r()) / limb.twigMax : kind === 'arm' ? 0.35 + 0.65 * (i + r() * 0.7) / limb.twigMax : 0.5 + 0.48 * r());
      }
      limb.twigAt.sort((a, b) => a - b);
      limb.root = P[0].slice(); limb.pair = pair !== 0;
      this.limbs.push(limb);
      return limb;
    }

    frame(l, s) { // rāmis ceļa attālumā s
      const x = clamp(s / l.L, 0, 1) * PATH, k = Math.min(PATH - 1, x | 0), f = x - k;
      const m = (A) => [mix(A[k][0], A[k + 1][0], f), mix(A[k][1], A[k + 1][1], f), mix(A[k][2], A[k + 1][2], f)];
      return { P: m(l.P), T: m(l.T), S: m(l.S), N: m(l.N) };
    }

    addTwig(l, q) {
      const r = this.r, tree = l.rc.tree;
      if (this.twigs.length > 260) return;
      const edge = r() < 0.5 ? 0 : l.I, tip = q > 0.9;
      const j = tip ? l.J : clamp(Math.round(q * l.J), 1, l.J), i = tip ? (r() * (l.I + 1)) | 0 : edge;
      const f = this.frame(l, l.front * q), sg = i < l.I / 2 ? -1 : 1;
      let d = tip ? add(f.T, f.S, (i / l.I - 0.5) * 1.6) : add(norm(add(f.S, f.S, 0)), f.T, 0.0).map((x) => x * sg);
      d = add(d, tip ? f.N : f.T, tip ? (r() - 0.5) * 0.7 : 0.4 + r() * 0.7);
      d[1] += (r() - 0.45) * 0.7;
      const len = (tree ? 0.13 + r() * 0.14 : 0.1 + r() * 0.19), n = 5;
      const mk = (parent, at, dir, len, r0, bead, depth) => {
        const ax = norm([r() - 0.5, r() - 0.5, r() - 0.5]), bend = (r() - 0.5) * (tree ? 1.3 : 2.4);
        const pts = [[0, 0, 0]];
        let v = norm(dir), p = [0, 0, 0];
        for (let k = 1; k < n; k++) { p = add(p, v, len / (n - 1)); pts.push(p); v = turn(v, ax, bend / (n - 1)); }
        const tw = { limb: l, i, j, parent, at, pts, end: v, r0, bead, p: 0, speed: 1.7 + r() * 0.9, born: this.time, base: 0, g: l.g + r() * 0.2, depth };
        this.twigs.push(tw);
        return tw;
      };
      if (l.rc.hang) { // lāsteka: gandrīz taisni lejup, garumi ļoti dažādi
        const v = norm([(r() - 0.5) * 0.35, -1, (r() - 0.5) * 0.35]), k = Math.pow(r(), 1.8);
        const t = mk(null, 0, v, 0.08 + k * (this.narrow ? 0.95 : 0.74), 0.011 + k * 0.008 + r() * 0.004, 0.011 + r() * r() * 0.016, 0);
        t.i = (r() * (l.I + 1)) | 0; t.speed *= 0.55;
        for (let q = 1; q < n; q++) { t.pts[q][0] = v[0] * -t.pts[q][1] + (r() - 0.5) * 0.02; t.pts[q][2] = v[2] * -t.pts[q][1] + (r() - 0.5) * 0.02; }
        return;
      }
      if (tree) { // koraļļa zars: dalās vēl un vēl, gali mezglaini
        const split = (par, dir, len, rad, depth) => {
          const kids = depth > 2 ? 0 : 2 + (r() < 0.35 ? 1 : 0);
          for (let c = 0; c < kids; c++) {
            const v = turn(norm(dir), norm([r() - 0.5, r() - 0.5, r() - 0.5]), (c % 2 ? -1 : 1) * (0.45 + r() * 0.5));
            const at = c === kids - 1 ? n - 1 : 2 + ((r() * 3) | 0), l2 = len * (0.55 + r() * 0.25);
            split(mk(par, at, v, l2, rad * 0.8, rad * (1.0 + r() * 0.7), depth), v, l2, rad * 0.8, depth + 1);
          }
        };
        split(mk(null, 0, d, len, 0.0145, 0.016, 0), d, len, 0.0145, 1);
        return;
      }
      const main = mk(null, 0, d, len, 0.0098 + r() * 0.003, 0.0125 + r() * r() * 0.017, 0);
      if (r() < 0.7) {
        const kids = r() < 0.45 ? 2 : 1;
        for (let c = 0; c < kids; c++) {
          const at = 1 + ((r() * (n - 2)) | 0), a = norm([r() - 0.5, r() - 0.5, r() - 0.5]);
          mk(main, at, turn(norm(d), a, (r() < 0.5 ? -1 : 1) * (0.7 + r() * 0.7)), len * (0.4 + r() * 0.35), 0.0075, 0.0095 + r() * 0.008, 1);
        }
      }
    }

    // Kunkulis: gabaliņi, kas pumpurojas cits no cita. pore = porains, shell = pārplīsuši burbuļi, crumb = drupatas.
    makeLump(type, n, E) {
      const r = this.r, big = type !== 'crumb', B = [], e = this.narrow ? [E[0] * 0.8, E[1] * 1.35, E[2]] : E;
      const tilt = (r() - 0.5) * 0.9, cy = -e[1] * 0.72, sq = 0.7 + r() * 0.5;
      const size = () => (type === 'pore' ? 0.045 + r() * 0.055 : type === 'shell' ? 0.04 + Math.pow(r(), 2.5) * 0.115 : 0.014 + r() * r() * 0.032);
      B.push({ p: [0, -0.09, 0], r: big ? size() : 0.03, par: -1, at: 0 });
      for (let i = 1; i < n; i++) {
        for (let k = 0; k < 14; k++) {
          const par = (B.length * Math.pow(r(), big ? 0.75 : 0.6)) | 0, q = B[par], rad = size();
          const d = norm([(r() - 0.5) * e[0] * sq, (r() - 0.56) * e[1], (r() - 0.5) * e[2]]);
          const p = add(q.p, d, (q.r + rad) * (type === 'shell' ? 0.86 : 0.76)), x = p[0] / e[0], y = (p[1] - cy - tilt * p[0]) / e[1], z = p[2] / e[2];
          if (x * x + y * y + z * z > 1 || p[1] > 0.1) continue;
          B.push({ p, r: rad, par, at: (i / n) * 0.8, ph: r() * 6.28, g: r() * 40 });
          break;
        }
      }
      return { type, B, p: 0, now: B.map(() => null) };
    }
    growLump(L, drive, sway) {
      if (L.p === 0 && drive < 0.05) return;
      // Otrs kunkulis izaug tikai no jau esošas otrā gabala ietekas, citādi tas karātos atsevišķi.
      const root = L.pair ? L.root || (L.root = this.limbs.find((l) => l.pair && l.p > 0.12)) : null;
      if (L.pair && !root) return;
      if (L.born === undefined) L.born = this.time;
      L.p += (1.06 - L.p) * (L.pair ? 1.1 : 0.62) * this.pace(L.born, L.B.length) * drive; // otrais sāk vēlāk, tāpēc aug ātrāk
      L.x = L.x === undefined ? this.ix : L.x;
      for (let i = 0; i < L.B.length; i++) {
        const b = L.B[i], par = b.par < 0 ? null : L.now[b.par], g = b.par < 0 ? smooth(-0.02, 0.1, L.p) : smooth(b.at, b.at + 0.2, L.p);
        if (g <= 0.01 || (b.par >= 0 && !par)) { L.now[i] = null; continue; }
        // Jaunais gabaliņš izspiežas no vecākā, nevis parādās gaisā. Kunkulis lēni seko strūklai.
        if (b.par >= 0 && b.x === undefined) b.x = (this.ix - L.x) * 0.35;
        const o = par ? L.B[b.par].p : null, w = sway * this.fluid;
        const p = par ? [par[0] + (b.p[0] - o[0]) * g + b.x * g * 0.25, par[1] + (b.p[1] - o[1]) * g, par[2] + (b.p[2] - o[2]) * g] : root ? root.root.slice() : [L.x + b.p[0], b.p[1], b.p[2]];
        const rad = b.r * (0.25 + 0.75 * g) * (1 + 0.07 * w * Math.sin(this.time * 6 + (b.ph || 0)));
        this.fit(p, 0.04 + b.r * 0.5);
        L.now[i] = p;
        const d = Math.hypot(p[0] - this.ix, p[1], p[2]);
        const heat = clamp(this.pourGlow * (Math.exp(-d / 0.17) + 0.6 * Math.exp(-(L.p - b.at) * 9)) + 0.24 * this.fluid, 0, 1);
        const kind = L.type === 'pore' ? smooth(0.25, 1, g) * (1 - 0.3 * this.fluid) : L.type === 'shell' ? 2 : 0;
        const j = b.par < 0 ? (root || this.limbs[0] || {}).rootNode : undefined;
        const k = this.node(p, rad, 0, 0, 0, heat, kind, L.type === 'shell' ? smooth(0.45, 1, g) * (0.6 + 0.4 * Math.sin(b.ph || 0)) : 0, 0, b.g || 1);
        if (j !== undefined) this.cap(k, j);
        this.cap(k, k);
      }
    }

    addBridge() {
      const r = this.r, c = this.limbs.filter((l) => l.p > 0.45 && l.kind !== 'spike');
      if (c.length < 2) return;
      let best = null, bd = 1e9;
      for (let k = 0; k < 14; k++) {
        const a = c[(r() * c.length) | 0], b = c[(r() * c.length) | 0];
        if (a === b) continue;
        const ja = 3 + ((r() * (a.J - 4)) | 0), jb = 3 + ((r() * (b.J - 4)) | 0), ia = r() < 0.5 ? 0 : a.I, ib = r() < 0.5 ? 0 : b.I;
        const A = this.at(a.base + ja * (a.I + 1) + ia), B = this.at(b.base + jb * (b.I + 1) + ib);
        const d = Math.hypot(A[0] - B[0], A[1] - B[1], A[2] - B[2]);
        if (d > 0.16 && d < 0.62 && Math.abs(d - 0.3) < bd) { bd = Math.abs(d - 0.3); best = { a, b, ja, jb, ia, ib, d }; }
      }
      if (!best) return;
      this.bridges.push(Object.assign(best, {
        p: 0, sag: [(r() - 0.5) * 0.3, -0.12 - r() * 0.3, (r() - 0.5) * 0.3], r0: 0.0105 + r() * 0.006, g: r() * 60, base: 0, bead: r() < 0.4,
      }));
    }

    get pile() { return this.limbs.length > 0; } // vai uz dibena jau kaut kas ir (šļakata neskaitās)
    at(i) { const o = i * 12, n = this.nodes; return [n[o], n[o + 1], n[o + 2]]; }

    // flow, ix: cik metāla šobrīd nonāk līdz dibenam un kur; top, tx: tas pats pie ūdens virsmas; sway: vai šķidrums šūpojas
    update(dt, flow, ix, sway, how, top, tx) {
      if (how) this.how = how;
      this.time += dt; this.dt = dt; this.jerk = sway < 1 ? 0 : 1; // samazinātā kustībā aug vienmērīgi
      const g = dt * PACE; // augšana: pilna forma ietilpst trīs sekunžu lējumā
      this.poured += g * flow;
      this.ix = ix;
      // Kamēr plūst, viss ir šķidrs; pēc tam sastingst no galiem uz ieteku.
      this.fluid = flow > 0.02 || !this.pile ? Math.min(1, this.fluid + dt * 3) : Math.max(0, this.fluid - dt / 0.75);
      this.pourGlow += ((flow > 0.02 ? 1 : 0) - this.pourGlow) * (1 - Math.exp(-dt / (flow > 0.02 ? 0.12 : 0.28)));
      const drive = this.drive = (this.drive || 0) + (flow - (this.drive || 0)) * (1 - Math.exp(-dt / (flow > (this.drive || 0) ? 0.12 : 0.42)));

      if (!this.chosen && this.poured > 0.01) {
        this.chosen = true;
        this.kind = this.choose(this.kind); this.rc = RECIPES[this.kind];
        this.spread = (this.rc.spread || 0.05 + this.r() * 0.16) * (this.narrow ? 0.7 : 1);
        this.outline(); this.addLumps(this.rc, 1);
      }
      if (!this.second && this.poured > 1.5) { // roka pa ceļam mainījusies: piejaucas otra dzimta
        const k = this.choose(this.r2() < 0.3 ? PLAIN[(this.r2() * PLAIN.length) | 0] : this.kind, this.r2);
        this.second = RECIPES[k]; this.kind2 = k;
        if (k !== this.kind) this.addLumps(this.second, 0.6);
      }
      while (this.poured > this.nextLimb && this.limbs.length < this.rc.max + (this.second && this.second !== this.rc ? 4 : 0)) {
        this.addLimb(ix);
        this.tv += (this.kick() - 0.5) * 2.4; this.drops = (this.drops || 0) + 1; // porcija uzkrīt virsū: viss gabals sašūpojas
        const n = this.limbs.length;
        this.nextLimb += (n < 4 ? 0.13 : 0.24 + Math.min(n, 16) * 0.035 + this.r() * 0.18) * (this.rc.slow || 1);
      }
      if (this.poured > this.nextBridge && this.bridges.length < 9) {
        this.addBridge();
        this.nextBridge += 0.35 + this.r() * 0.3;
      }

      this.nNodes = this.nQuads = this.nCaps = 0;
      for (const l of this.limbs) this.growLimb(l, drive, sway);
      // Pirmais trieciens ir lielākais; pēc tam strūkla šļakstās sīkāk un nevienmērīgi.
      if (top <= 0.02) this.calm = (this.calm || 0) + dt;
      if (top > 0.05 && this.calm !== 0) { this.addSplash(tx, (this.limbs.length > 1 ? 0.75 : 1.15) * (0.7 + 0.6 * this.how.high)); this.calm = 0; this.nextSplash = this.time + 0.3; }
      else if (top > 0.4 && this.time > this.nextSplash) { this.addSplash(tx, 0.22 + this.rs() * 0.4); this.nextSplash = this.time + 0.14 + this.rs() * 0.3; }
      // Šļakata paliek, kur metāls trāpīja; ja strūkla aizgājusi prom, tā sakrīt ātrāk.
      for (const l of this.splash) l.t += dt * (1 + 1.5 * (top > 0.05 ? smooth(0.08, 0.22, Math.abs(tx - l.x)) : 0) * smooth(0.2, 0.4, l.t / l.life));
      this.splash = this.splash.filter((l) => l.t < l.life);
      // Ietekas dzīsla: savieno visu zaru saknes, lai arī slīdošs lējums paliek viens gabals.
      for (let k = 0, prev = -1; k < this.limbs.length; k++) {
        const l = this.limbs[k], g = smooth(0, 0.25, l.p), i = this.node(l.root, 0.026 * g + 0.004, 0, 0, 0, this.nodes[l.base * 12 + 7], 0, 0, 0, l.g);
        l.rootNode = i; this.cap(i, l.base + (l.I >> 1)); // zars ir savienots ar savu ieteku, nevis tikai blakus tai
        if (prev < 0) this.cap(i, i);
        else { // starp ietekām metāls sastingst kā nelīdzena, ieliekta josla, nevis stienis
          const A = this.limbs[k - 1].root, B = l.root, d = Math.hypot(A[0] - B[0], A[1] - B[1], A[2] - B[2]), m = Math.max(1, Math.min(9, Math.round(d / 0.055)));
          for (let j = 1, at = prev; j <= m; j++) {
            const q = j / m, s = Math.min(1, d * 3) * Math.sin(q * Math.PI), a = l.g + q * 6;
            const e = j === m ? i : this.node(this.fit([mix(A[0], B[0], q) + 0.02 * s * Math.sin(a * 2.1), mix(A[1], B[1], q) - 0.075 * s + 0.028 * s * Math.sin(a * 1.7 + 1), mix(A[2], B[2], q) + 0.07 * s * Math.sin(a * 1.3)], 0.05), (0.013 + 0.011 * Math.abs(Math.sin(a * 2.7))) * g, 0, 0, 0, this.nodes[l.base * 12 + 7], 0, 0, 0, l.g);
            this.cap(at, e); at = e;
          }
        }
        prev = i;
      }
      if (flow > 0.02 && this.pile) { // vieta, kur strūkla tagad ietek kaudzē
        const l = this.limbs[this.limbs.length - 1], i = this.node([ix, -0.03, 0], 0.012 + 0.024 * Math.min(1, drive * 1.5), 0, 0, 0, 0.95, 0, 0, 0, l.g);
        this.cap(i, i); if (Math.abs(ix - l.root[0]) < 0.22) this.cap(i, this.node(l.root, 0.02, 0, 0, 0, 0.9, 0, 0, 0, l.g));
      }
      for (const l of this.lumps) this.growLump(l, drive, sway);
      for (const t of this.twigs) this.growTwig(t, drive);
      for (const b of this.bridges) this.growBridge(b, g, drive);
      this.settle(dt, flow);
      for (const c of this.splash) this.growSplash(c);
      this.alive = this.fluid > 0 || (this.free && this.rest - this.Y > 0.002) || drive > 0.002 || this.pourGlow > 0.004 || this.splash.length > 0;
    }

    // Cik laika zaram vai kunkulim šajā kadrā paiet tā paša ritmā. k: cik ļoti ritms jūtams.
    pace(born, g, k = 1) {
      if (!this.jerk || !this.dt) return this.dt * PACE;
      const T = rhythm(g), t = this.time - born;
      return mix(this.dt, beat(t, T) - beat(Math.max(0, t - this.dt), T), k) * PACE;
    }

    // Forma guļ uz dibena: zemākais punkts balstās, ieteka ceļas līdz ar kaudzi, jaunas porcijas to sašūpo.
    settle(dt, flow) {
      const n = this.nodes, N = this.nNodes;
      if (!N) return;
      this.tv += ((this.lie * Math.min(1, this.limbs.length / 5) - this.tilt) * 60 - this.tv * 8) * dt; this.tilt += this.tv * dt;
      const c = Math.cos(this.tilt), s = Math.sin(this.tilt), x0 = this.ix, L = this.min[0] + 0.07, R = this.max[0] - 0.07;
      let low = 0, out = 0;
      for (let i = 0; i < N; i++) {
        const o = i * 12, x = n[o] - x0, y = n[o + 1];
        n[o] = x0 + x * c - y * s; n[o + 1] = x * s + y * c;
        low = Math.min(low, n[o + 1] - n[o + 3]); out = Math.max(out, L - n[o], n[o] - R);
      }
      if (out > 0) this.lie *= 1 - Math.min(1, dt * 5); // par tuvu lauka malai: guļ taisnāk
      // Kaudze aug tikai tik ātri, cik metāla pienācis. Kas vēl būtu zem dibena, izplūst pa to, un jau sastingušie gali paliek, kur nokrituši.
      this.dry = flow > 0.02 ? 0 : (this.dry || 0) + dt;
      const wet = this.dry < 0.3, rest = this.rest = this.floor + 0.015 - low;
      // Mīksta kaudze zem jauna metāla svara ik pa brīdim nosēžas, izplūst sānis un sasveras; tad aug tālāk.
      if (wet && this.poured > this.nextSlump) {
        const h = this.Y - this.floor;
        this.sagTo = Math.min(0.3, 0.05 + h * (0.3 + 0.22 * this.re())); this.pushTo = 1; this.lie += (this.re() - 0.5) * 0.3; this.tv += (this.re() - 0.5) * 2.2;
        this.nextSlump += 0.9 + 1.1 * this.re(); this.drops = (this.drops || 0) + 1;
      }
      this.sag += (this.sagTo - this.sag) * (1 - Math.exp(-dt * 20)); this.sagTo *= Math.exp(-dt * 0.9); this.pushTo *= Math.exp(-dt * (wet ? 0.8 : 3)); this.push += (this.pushTo - this.push) * (1 - Math.exp(-dt * 7));
      const up = !wet && !this.free ? Math.min(rest, this.Y) : wet ? Math.min(rest, this.floor + 0.02 + 0.42 * Math.pow(this.poured, 0.75)) - this.sag : rest, slip = 0.75 * Math.exp(-this.poured * 0.9) + 0.35 * this.push;
      this.Y += (up - this.Y) * (1 - Math.exp(-dt * (wet ? 12 : 6)));
      for (let i = 0; i < N; i++) {
        const o = i * 12, h = n[o + 1] + this.Y - this.floor - n[o + 3] * 0.7, flat = smooth(0.02, -0.12, h);
        if (slip > 0.03 && h < 0) { // pirmais metāls izšļācas pa dibenu uz visām pusēm
          let dx = n[o] - x0, dz = n[o + 2]; const l = Math.hypot(dx, dz) + 0.16, a = n[o + 11] * 7; dx = dx / l + 0.35 * Math.cos(a); dz = dz / l + 0.35 * Math.sin(a);
          n[o] -= dx * h * slip; n[o + 2] = clamp(n[o + 2] - dz * h * slip, this.min[2] + 0.06, this.max[2] - 0.06);
        }
        const e = Math.max(0, n[o + 3] - 0.035); // resns gabals pie malas paliek 3D kastē, citādi to nogriež taisni
        n[o] = clamp(n[o], L - 0.03 + e, R + 0.03 - e); n[o + 1] = this.floor + n[o + 3] * 0.7 + 0.5 * (h + Math.sqrt(h * h + 0.0009));
        const over = n[o + 1] + 0.2; if (over > 0) n[o + 1] = -0.2 + 0.14 * Math.tanh(over / 0.14); // zari paliek zem ūdens
        if (flat > 0) { n[o + 3] *= 1 + 0.35 * flat; n[o + 8] *= 1 + 1.1 * flat; } // uz dibena metāls ir biezāka peļķe
      }
    }

    // Kas vēl guļ saplacis uz dibena, iztaisnojas, kad gabalu ceļ. Ķermeni rēķina no gala formas: use to saņem, kamēr mezgli ir iztaisnoti.
    final(use) {
      const y = this.Y, push = this.push, all = () => this.update(0, 0, this.ix, 0, null, 0, 0);
      this.Y = this.rest; this.push = 0; all(); const r = use(this); this.Y = y; this.push = push; all();
      return r;
    }

    node(p, rad, u, q, w, heat, web, hole, front, g) {
      const i = this.nNodes < MAX_NODES ? this.nNodes++ : MAX_NODES - 1, o = i * 12, n = this.nodes;
      n[o] = p[0]; n[o + 1] = p[1]; n[o + 2] = p[2]; n[o + 3] = rad;
      n[o + 4] = u; n[o + 5] = q; n[o + 6] = w; n[o + 7] = heat;
      n[o + 8] = web; n[o + 9] = hole; n[o + 10] = front; n[o + 11] = g;
      return i;
    }
    cap(a, b) { if (this.nCaps < MAX_CAPS) { this.caps[this.nCaps * 2] = a; this.caps[this.nCaps * 2 + 1] = b; this.nCaps++; } }

    growLimb(l, drive, sway) {
      const age = this.time - l.born;
      // Pirmais izšāviens ir ātrs pats par sevi un beidzas nedaudz aiz pusceļa; pārējo zars paveic rāvienos.
      const rate = l.p < (this.jerk ? 0.6 : 0.7) ? (this.poured < 0.8 ? 8 : 4.6) : this.jerk ? 1.8 : 1.5;
      l.p += (1.02 - l.p) * l.speed * rate * this.pace(l.born, l.g, smooth(0.6, 0.68, l.p)) * drive;
      l.front = l.L * clamp(l.p, 0.02, 1);
      l.heat = Math.exp(-age * 1.15);
      const x = Math.floor(age / rhythm(l.g) + (1 + FROM) / 2); // rāviena vidus
      if (x !== l.beat && this.jerk && this.dt) { if (drive > 0.1 && (l.p - l.mark) * l.L > 0.05) this.pops.push([this.nNodes + l.J * (l.I + 1) + (l.I >> 1), Math.min(1, (l.p - l.mark) * l.L * 4)]); l.beat = x; l.mark = l.p; }
      const grow = l.front / l.L, prof = PROFILE[l.kind], I = l.I, J = l.J;
      const open = smooth(0.35, 0.95, grow) * l.hole; // caurumi atveras, plēvei izstiepjoties
      const W = l.W * Math.pow(grow, 0.75);
      const wide = l.W < 0.1 ? 0 : 0.016 * smooth(0.85, 0.1, this.fluid);
      l.base = this.nNodes;
      for (let j = 0; j <= J; j++) {
        const q = j / J, f0 = Math.pow(q, 0.9) * l.front, w = Math.max(0.004, W * prof(q));
        const liquid = this.fluid * smooth(2.1, 0.5, age) * smooth(-0.1, 0.5, this.fluid + (1 - q) * 0.4 - 0.25); // agrāk nokritušais jau ir ciets un nekustas
        const amp = sway * 0.03 * liquid * q;
        const t = this.time;
        const sw = [
          amp * Math.sin(t * 2.3 + q * 5 + l.ph), amp * Math.sin(t * 1.9 + q * 4 + l.ph * 2.1), amp * Math.cos(t * 2.1 + q * 6 + l.ph * 0.7),
        ];
        const d = Math.hypot(0, f0);
        const heat = clamp(this.pourGlow * Math.exp(-d / 0.2) * 1.0 + l.heat * 0.62 * Math.exp(-d / 0.55) * (0.4 + 0.6 * this.pourGlow) + 0.24 * liquid, 0, 1);
        const rad = l.rim * mix(1.35, l.kind === 'arm' ? 0.58 : 0.8, q) * mix(0.75, 1, grow);
        for (let i = 0; i <= I; i++) {
          const u = (i / I) * 2 - 1;
          // Viļņota gala mala: robi starp ribām.
          const sc = l.end * (0.5 - 0.5 * Math.cos(u * l.sc + l.ph)) + l.end * 0.7 * u * u;
          const f = this.frame(l, f0 * (1 - sc * smooth(0.55, 1, q)));
          const ww = w * (1 + 0.3 * Math.sin(q * 8 + l.ph + u * 1.7) * smooth(0.1, 0.4, q)); // nevienāda mala abās pusēs
          const a = u * l.cup, x = ww * Math.sin(a) / l.cup, y = w * (1 - Math.cos(a)) / l.cup;
          const rf = l.ruffle * grow * (0.35 + 0.65 * q) * (Math.sin(u * l.ruf + q * 5 + l.ph) * Math.abs(u) + 0.35 * Math.sin(q * 11 + u * 3 + l.g));
          const p = [
            f.P[0] + f.S[0] * x + f.N[0] * (y + rf) + sw[0],
            f.P[1] + f.S[1] * x + f.N[1] * (y + rf) + sw[1],
            f.P[2] + f.S[2] * x + f.N[2] * (y + rf) + sw[2],
          ];
          if (wide) { // stingstot plēve saraujas un saburzās
            const c = wide * q, g = l.g + i * 1.9 + j * 2.3;
            p[0] += c * Math.sin(g * 1.7 + j); p[1] += c * Math.sin(g * 2.3 + i * 0.7); p[2] += c * 1.5 * Math.cos(g * 1.3);
          }
          this.fit(p, 0.045);
          this.node(p, rad, u, q, w, heat, l.web * mix(1.5, 0.95, q), open, l.front, l.g);
        }
      }
      for (let j = 0; j < J; j++) for (let i = 0; i < I; i++) {
        if (this.nQuads >= MAX_QUADS) return;
        const a = l.base + j * (I + 1) + i, o = this.nQuads++ * 4;
        this.quads[o] = a; this.quads[o + 1] = a + 1; this.quads[o + 2] = a + I + 2; this.quads[o + 3] = a + I + 1;
      }
      while (l.twigs < l.twigMax && l.p > Math.min(0.93, l.twigAt[l.twigs])) this.addTwig(l, l.twigAt[l.twigs++]);
      if (l.kind === 'arm' || l.kind === 'spike') { // piliens zara galā
        const e = l.base + J * (I + 1) + ((I / 2) | 0), b = this.at(e), o = e * 12;
        const k = this.node(b, 0.021 * mix(1.35, 1, grow), 0, 1, 0, this.nodes[o + 7], 0, 0, l.front, l.g);
        this.cap(k, k);
      }
    }

    growTwig(t, drive) {
      const par = t.parent;
      if (par && par.p < (t.at / 4) * 0.8) { t.base = -1; return; }
      // Zariņš pēc liešanas vēl mirkli stiepjas, tad pilienā savelkas gals.
      t.p += (1 - t.p) * t.speed * this.pace(t.born, t.g * 3) * Math.max(drive, this.fluid * 0.55);
      const l = t.limb, k0 = par ? par.base + t.at : l.base + t.j * (l.I + 1) + t.i;
      if (par && par.base < 0) { t.base = -1; return; }
      const root = this.at(k0), h = this.nodes[k0 * 12 + 7], n = t.pts.length, g = t.p;
      t.base = this.nNodes;
      for (let k = 0; k < n; k++) {
        const q = k / (n - 1), a = t.pts[k];
        const p = this.fit([root[0] + a[0] * g, root[1] + a[1] * g, root[2] + a[2] * g], 0.04);
        const neck = t.r0 * mix(1.25, 0.6, Math.pow(q, 0.6)) * mix(0.6, 1, g);
        this.node(p, neck, 0, q, 0, h * (1 - 0.3 * q), 0, 0, 0, t.g);
        this.cap(k ? t.base + k - 1 : k0, t.base + k);
      }
      const tip = this.at(t.base + n - 1);
      const b = this.node(tip, t.bead * mix(0.5, 1, g), 0, 1, 0, h * 0.8, 0, 0, 0, t.g);
      this.cap(b, b);
    }

    growBridge(b, dt, drive) {
      b.p += (1.02 - b.p) * 2.0 * dt * Math.max(drive, this.fluid * 0.6);
      const ka = b.a.base + b.ja * (b.a.I + 1) + b.ia, kb = b.b.base + b.jb * (b.b.I + 1) + b.ib;
      const A = this.at(ka), B = this.at(kb), n = 9, g = clamp(b.p, 0, 1);
      const ha = this.nodes[ka * 12 + 7], hb = this.nodes[kb * 12 + 7];
      b.base = this.nNodes;
      for (let k = 0; k <= n; k++) {
        const q = (k / n) * g, s = 4 * q * (1 - q);
        const p = this.fit([mix(A[0], B[0], q) + b.sag[0] * s * b.d * 2, mix(A[1], B[1], q) + b.sag[1] * s * b.d * 2, mix(A[2], B[2], q) + b.sag[2] * s * b.d * 2], 0.04);
        this.node(p, b.r0 * (1 - 0.42 * s) * mix(0.6, 1, g), 0, q, 0, mix(ha, hb, q), 0, 0, 0, b.g);
        if (k) this.cap(b.base + k - 1, b.base + k);
      }
      if (b.bead) { const m = b.base + 5, p = this.at(m); const c = this.node(p, b.r0 * 1.5 * g, 0, 0, 0, ha, 0, 0, 0, b.g); this.cap(c, c); }
    }

    // Formas vidus un izmērs, lai gatavo var nolikt kadra centrā.
    bounds() {
      const lo = [9, 9, 9], hi = [-9, -9, -9], n = this.nodes;
      for (let i = 0; i < this.nNodes; i++) for (let k = 0; k < 3; k++) {
        const v = n[i * 12 + k];
        if (v < lo[k]) lo[k] = v;
        if (v > hi[k]) hi[k] = v;
      }
      return { lo, hi };
    }
  }

  LL.Form = Form;
  LL.KINDS = KINDS;
  LL.MAX = { NODES: MAX_NODES, QUADS: MAX_QUADS, CAPS: MAX_CAPS };
})();
