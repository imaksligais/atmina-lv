// Karstais kausiņš: sasveras rokā, metāls pārplūst pāri malai, un strūkla krīt no vietas, kur mala bija tajā brīdī.
(function () {
  'use strict';
  const LL = (window.LL = window.LL || {});
  const G = 3.4, R = 0.165, RIM = 0.035, LIP = R + 0.045, SINK = 3.2, V0 = 0.3, N = 40, FULL = 0.014, EMPTY = -0.15;
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));

  LL.Ladle = class {
    constructor(x, y) {
      this.x = x; this.y = y; this.vx = 0; this.vy = 0; this.th = 0; this.level = FULL; this.q = 0;
      this.slosh = 0; this.sv = 0; this.hist = []; this.t = 0; this.te = 0; this.ph = [0, 1, 2, 3].map(() => Math.random() * 6.28);
      this.hit = 0; this.hx = x; this.land = 0; this.lx = x; this.air = false; this.dribble = 0; this.out = new Float32Array(N * 4); this.span = [-0.16, 0.05];
      this.fast = 0.5; this.speed = 0; this.most = 0; this.high = 0.5; // kā lej: vidējais un lielākais rokas ātrums, augstums
    }
    get empty() { return this.level <= EMPTY; }
    lip() { const c = Math.cos(this.th), s = Math.sin(this.th); return [this.x + LIP * (1 - c) - RIM * s, this.y + RIM * c - LIP * s]; }

    // aim: kur roka grib malu; pour: vai gāž; steady: bez rokas trīcēšanas
    // deep: līdz kurai vietai zem ūdens strūkla krīt (kaudzes virsa)
    step(dt, aim, pour, steady, nod, deep = -0.16) {
      this.deep = deep;
      this.t += dt;
      const k = 34, ax = k * (aim[0] - this.x) - 2 * Math.sqrt(k) * this.vx, ay = k * (aim[1] - this.y) - 2 * Math.sqrt(k) * this.vy;
      this.vx += ax * dt; this.vy += ay * dt; this.x += this.vx * dt; this.y += this.vy * dt;
      // šķidrums kausiņā šūpojas pretī kustībai
      this.sv += (-95 * this.slosh - 3.2 * this.sv - ax * 1.5) * dt; this.slosh = clamp(this.slosh + this.sv * dt, -0.35, 0.35);

      const drop = RIM * Math.cos(this.th) - LIP * Math.sin(this.th), over = this.level - drop + this.slosh * 0.06;
      this.q = this.empty ? this.q * Math.exp(-dt * 9) : Math.pow(clamp(over / 0.05, 0, 1.15), 1.3);
      const p = this.ph, t = this.t, shake = steady ? 0 : 0.2 * Math.sin(t * 1.7 + p[0]) + 0.16 * Math.sin(t * 3.9 + p[1]) + 0.1 * Math.sin(t * 7.3 + p[2]);
      if (pour) this.th = Math.min(1.45, this.th + clamp((0.74 + shake - this.q) * 2.4, -0.9, 1.7) * dt);
      else this.th += ((nod || 0) - this.th) * (1 - Math.exp(-dt * 5.5)); // nod: viegls mājiens, kas parāda kustību
      this.level = Math.max(EMPTY, this.level - this.q * dt * 0.092);

      this.te += dt;
      const l = this.lip();
      this.fast += (clamp((l[1] - 0.42) / 0.7, 0, 1) - this.fast) * (1 - Math.exp(-dt * 3)); // cik augstu ir mala: tik ātri metāls iekrīt ūdenī
      this.hist.unshift({ t: this.t, x: l[0], y: l[1], vx: this.vx * 0.85 - 0.10 - 0.16 * this.q, vy: V0 - Math.min(0, this.vy) * 0.3, q: this.q > (pour ? 0.03 : 0.3) ? this.q : 0, te: this.te });
      while (this.hist.length > 400 || (this.hist.length > 2 && this.t - this.hist[this.hist.length - 1].t > 2)) this.hist.pop();
      this.trace(l);
    }

    // Kur tagad ir metāls, kas izlija brīdī h. Gaisā tas krīt brīvi, ūdenī ātrums tuvojas nemainīgam un sāniskā kustība norimst.
    where(h) {
      const a = this.t - h.t, s = (Math.sqrt(h.vy * h.vy + 2 * G * Math.max(0, h.y)) - h.vy) / G, w = a - s;
      if (w <= 0) return [h.x + h.vx * a, h.y - h.vy * a - 0.5 * G * a * a];
      return [h.x + h.vx * (s + (1 - Math.exp(-5 * w)) / 5), -(SINK * w + (h.vy + G * s - SINK) * (1 - Math.exp(-7 * w)) / 7)];
    }

    // Strūkla augstumos: kur tagad ir metāls, kas izlijis pirms brīža.
    trace(l) {
      const H = this.hist, y0 = this.deep, dy = (Math.max(l[1], 0.1) + 0.03 - y0) / (N - 1), at = (h) => this.where(h);
      this.span = [y0, dy]; this.air = false; this.hit = 0; this.land = 0;
      let lo = 9, hi = -9, k = 0, A = at(H[0]);
      for (let i = N - 1; i >= 0; i--) {
        const y = y0 + i * dy, o = i * 4;
        let B = k + 1 < H.length ? at(H[k + 1]) : null;
        while (B && B[1] > y) { k++; A = B; B = k + 1 < H.length ? at(H[k + 1]) : null; }
        let x = A[0], q = 0, te = H[k].te;
        if (y >= A[1]) q = H[k].q;
        else if (B) { const f = (A[1] - y) / Math.max(1e-5, A[1] - B[1]); x = A[0] + (B[0] - A[0]) * f; q = H[k].q + (H[k + 1].q - H[k].q) * f; te += (H[k + 1].te - te) * f; }
        // Zem ūdens strūkla nav stieple: ūdens to izloka, metāls sakrājas koniskos biezumos un pa vidu pārtrūkst. Viss piesiets metālam (te), tāpēc krīt līdzi.
        // Jo ātrāk iekritis (no augstāka), jo vairāk; pie kaudzes viss norimst, lai strūkla tiek tieši tur, kur krājas metāls.
        let fat = 1, torn = 0;
        if (y < 0) {
          const d = -y, end = clamp((y - y0) / 0.28, 0, 1), wild = 0.45 + 0.75 * this.fast, p = this.ph;
          x += (0.032 + 0.045 * wild * Math.min(1, d) * end) * Math.min(1, d * 1.6) * (Math.sin(te * 7.3) + 0.6 * Math.sin(te * 12.7 + 1));
          const f = te * 4.3 + 0.5 * Math.sin(te * 2.7 + p[0]), saw = f - Math.floor(f); // biezums ar asu priekšu un garu asti
          const n = 0.5 + 0.3 * Math.sin(te * 9.1 + p[1]) + 0.2 * Math.sin(te * 5.3 + p[2]);
          fat = 1 + end * wild * clamp(d * 1.5, 0, 1) * (1.15 * (1 - saw) * (1 - saw) * (0.4 + n) - 0.32);
          torn = end * clamp((n + 0.55 * this.fast + 0.35 * clamp(d - 0.35, 0, 1) - 1.1) * 3.2, 0, 0.95);
        }
        const v = Math.sqrt(0.55 * 0.55 + 2 * G * Math.max(0, l[1] - Math.max(y, 0)));
        if (i === 1) this.land = q; // arī pārtrūkusi strūkla līdz dibenam aiznes savu metālu
        if (y < 0 && B && Math.abs(A[0] - B[0]) > 3.5 * (A[1] - B[1])) q = 0; // strauji kustinot, strūkla ūdenī pārtrūkst
        const r = q > 0.03 ? 0.041 * Math.sqrt(q) * Math.sqrt(0.62 / v) : 0;
        this.out[o] = x; this.out[o + 1] = r * fat; this.out[o + 2] = te; this.out[o + 3] = torn;
        if (r > 0) { lo = Math.min(lo, x); hi = Math.max(hi, x); if (y > y0 + dy) this.air = true; if (y > -0.03 && y <= dy - 0.03) { this.hit = q; this.hx = x; } }
        if (i === 1 ? this.land > 0 : r > 0 && y > 0) this.lx = x;
      }
      this.bound = hi >= lo ? [(lo + hi) / 2, (hi - lo) / 2 + 0.11] : [0, 0];
      this.ends(l, y0, dy, at);
    }
    // Šķidram metālam gals ir apaļš piliens, nevis smaile: abos galos strūklu nogriež un malu patur resnu.
    ends(l, y0, dy, at) {
      const H = this.hist, o = this.out;
      let low = -1, high = -1;
      for (let k = H.length - 1; k >= 0 && low < 0; k--) if (H[k].q > 0) low = k;
      for (let k = 0; k < H.length && high < 0; k++) if (H[k].q > 0) high = k;
      this.bot = y0; this.top = l[1];
      if (low < 0) return;
      const front = at(H[low]), tail = at(H[high]);
      if (front[1] > y0) this.bot = front[1];
      if (high > 0) this.top = tail[1];
      const fat = (i, r, x) => { if (i >= 0 && i < N && o[i * 4 + 1] < r) { if (!o[i * 4 + 1]) o[i * 4] = x; o[i * 4 + 1] = r; } };
      for (let i = 0; i < N; i++) {
        const y = y0 + i * dy;
        if (front[1] > y0 && y < front[1] + 0.13) o[i * 4 + 3] = 0; // pats priekšgals ir viens vesels piliens
        if (front[1] > y0 && y < front[1] + 0.13) fat(i, 0.029 - 0.013 * clamp((y - front[1]) / 0.13, 0, 1), front[0]); // smags piliens strūklas priekšā
        if (high > 0 && y > tail[1] - 0.1) fat(i, 0.0115, tail[0]);
        if (high > 0) o[i * 4 + 3] = Math.max(o[i * 4 + 3], Math.min(1.15, (this.t - H[high].t) * 4.5)); // atrāvusies strūkla sadalās pilienos
      }
    }
    // Pēc noliešanas no malas vēl nopil daži pilieni.
    drips(dt, pour, make) {
      if (this.q > 0.1) this.dribble = 1;
      else if (!pour && this.dribble > 0) {
        this.dribble -= dt * 0.9;
        if (Math.random() < dt * 7 * this.dribble) { const l = this.lip(); make(l[0] - 0.01, l[1] - 0.02, 0.009 + Math.random() * 0.008); }
      }
    }
  };
  LL.Ladle.SHAPE = { R, RIM, LIP };
})();
