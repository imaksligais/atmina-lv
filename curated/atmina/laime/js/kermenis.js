// Sastingušais gabals kā ciets ķermenis: svars, cēlējspēks, ūdens pretestība, atsitiens pret trauka dibenu.
(function () {
  'use strict';
  const LL = (window.LL = window.LL || {});
  const G = 3.4;            // palēnināta gravitācija, tā pati, kas strūklai un pilieniem
  const FLOAT = 1 / 7.3;    // ūdens un alvas blīvuma attiecība
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

  const Q = (LL.quat = {
    mul: (a, b) => [
      a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1], a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
      a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3], a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]],
    norm: (q) => { const l = Math.hypot(q[0], q[1], q[2], q[3]) || 1; return q.map((x) => x / l); },
    axis: (x, y, z, a) => { const s = Math.sin(a / 2); return [x * s, y * s, z * s, Math.cos(a / 2)]; },
    // pagriež ar leņķisko ātrumu w laikā dt
    spin: (q, w, dt) => { const a = Math.hypot(w[0], w[1], w[2]); return a < 1e-6 ? q : Q.norm(Q.mul(Q.axis(w[0] / a, w[1] / a, w[2] / a, a * dt), q)); },
    rot: (q, v) => { const t = cross(q, v).map((x) => 2 * x), u = cross(q, t); return [v[0] + q[3] * t[0] + u[0], v[1] + q[3] * t[1] + u[1], v[2] + q[3] * t[2] + u[2]]; },
    // matrica pasaule -> objekts, kolonnām (WebGL secībā)
    inv: (q) => { const X = Q.rot(q, [1, 0, 0]), Y = Q.rot(q, [0, 1, 0]), Z = Q.rot(q, [0, 0, 1]); return [X[0], Y[0], Z[0], X[1], Y[1], Z[1], X[2], Y[2], Z[2]]; },
  });

  function invert(m) { // simetriska 3x3
    const [a, b, c, d, e, f] = m, A = d * f - e * e, B = c * e - b * f, C = b * e - c * d, k = 1 / (a * A + b * B + c * C);
    return [A * k, B * k, C * k, (a * f - c * c) * k, (b * c - a * e) * k, (a * d - b * b) * k];
  }

  LL.Body = class {
    constructor(form) {
      const n = form.nodes, step = Math.max(1, Math.floor(form.nNodes / 90)), P = [];
      let M = 0, A = 0;
      const C = [0, 0, 0];
      for (let i = (step / 2) | 0; i < form.nNodes; i += step) {
        const o = i * 12, r = n[o + 3], m = r * r * r + 1e-7, a = r + 0.004; // masa aug ar tilpumu, pretestība ar laukumu
        P.push({ p: [n[o], n[o + 1], n[o + 2]], m, a, r }); M += m; A += a;
        for (let k = 0; k < 3; k++) C[k] += n[o + k] * m;
      }
      this.C = C.map((x) => x / M);
      const I = [0, 0, 0, 0, 0, 0]; // xx xy xz yy yz zz
      for (const q of P) {
        q.m /= M; q.a /= A; q.p = q.p.map((x, k) => x - this.C[k]);
        const [x, y, z] = q.p, m = 0.5 * q.m + 0.5 / P.length;
        I[0] += m * (y * y + z * z); I[1] -= m * x * y; I[2] -= m * x * z; I[3] += m * (x * x + z * z); I[4] -= m * y * z; I[5] += m * (x * x + y * y);
      }
      I[0] += 0.006; I[3] += 0.006; I[5] += 0.006;
      this.I = invert(I); this.P = P;
      this.measure(form);
      this.pos = this.C.slice(); this.v = [0, 0, 0]; this.q = [0, 0, 0, 1]; this.w = [0, 0, 0];
      this.rest = 0; this.touched = false; this.low = this.pos.slice(); this.wet = 1;
      this.form = form; this.home = this.q; this.free = false; // free: cilvēks to jau groza pats
    }

    // Uz dibena forma guļ saplakusi, bet ķermenis ir rēķināts no iztaisnotās, un izlasē zemāko zaru bieži nav: tā iegrima dibenā.
    // Tāpēc dibenu jūt arī redzamās formas malējie punkti; svara un pretestības tiem nav.
    lie(form) {
      const n = form.nodes, C = this.C;
      for (const i of this.outer(form)) { const o = i * 12; if (n[o + 1] < C[1]) this.P.push({ p: [n[o] - C[0], n[o + 1] - C[1], n[o + 2] - C[2]], m: 0, a: 0, r: n[o + 3] }); }
    }
    // Rādiuss no smaguma centra; formai augot, tas mainās.
    measure(form) {
      const n = form.nodes, C = this.C; this.R = 0.2;
      for (let i = 0; i < form.nNodes; i++) this.R = Math.max(this.R, Math.hypot(n[i * 12] - C[0], n[i * 12 + 1] - C[1], n[i * 12 + 2] - C[2]) + n[i * 12 + 3]);
      this.R += 0.02;
      this.hull = this.outer(form);
    }
    outer(form) {
      const n = form.nodes;
      // Malējie punkti 240 virzienos: ar tiem pietiek, lai zinātu, cik vietas forma un tās ēna aizņem jebkurā leņķī.
      const far = new Set();
      for (let d = 0; d < 240; d++) {
        const y = 1 - (d + 0.5) / 120, a = d * 2.39996, s = Math.sqrt(1 - y * y), x = Math.cos(a) * s, z = Math.sin(a) * s;
        let top = -9e9, at = 0;
        for (let i = 0; i < form.nNodes; i++) { const o = i * 12, v = n[o] * x + n[o + 1] * y + n[o + 2] * z + n[o + 3]; if (v > top) { top = v; at = i; } }
        far.add(at);
      }
      return [...far];
    }
    randomPose() { return Q.mul(Q.axis(0, 0, 1, (Math.random() * 2 - 1) * Math.PI), Q.mul(Q.axis(1, 0, 0, (Math.random() - 0.5) * 0.5), Q.axis(0, 1, 0, Math.random() * 2 - 1))); }
    // Cik raiba ir ēnas mala, ja gaisma nāk no virziena d: pilnam plankumam maz, zariem daudz.
    ragged(q, d) {
      const n = 44, k = n / (2.1 * this.R), g = new Uint8Array(n * n), P = this.points(q, true), sx = d[0] / d[2], sy = d[1] / d[2];
      for (let i = 0; i < P.length; i += 4) {
        const u = ((P[i] - P[i + 2] * sx) * k + n / 2) | 0, v = ((P[i + 1] - P[i + 2] * sy) * k + n / 2) | 0;
        for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) if (u + a >= 0 && u + a < n && v + b >= 0 && v + b < n) g[(v + b) * n + u + a] = 1;
      }
      let area = 0, edge = 0;
      for (let i = n; i < n * n - n; i++) if (g[i]) { area++; edge += 4 - g[i - 1] - g[i + 1] - g[i - n] - g[i + n]; }
      return edge / Math.sqrt(area || 1);
    }
    // Formas malējie (all: visi) punkti šajā leņķī, no centra: x, y, z un resnums.
    points(q, all) {
      const m = Q.inv(q), n = this.form.nodes, C = this.C, out = [], N = all ? this.form.nNodes : this.hull.length;
      for (let j = 0; j < N; j++) {
        const o = (all ? j : this.hull[j]) * 12, x = n[o] - C[0], y = n[o + 1] - C[1], z = n[o + 2] - C[2];
        out.push(m[0] * x + m[1] * y + m[2] * z, m[3] * x + m[4] * y + m[5] * z, m[6] * x + m[7] * y + m[8] * z, n[o + 3]);
      }
      return out;
    }
    // Atspere uz izstādes leņķi pa īsāko ceļu.
    face(dt, k) {
      const e = Q.mul(this.q, [-this.home[0], -this.home[1], -this.home[2], this.home[3]]), s = e[3] < 0 ? -1 : 1;
      for (let i = 0; i < 3; i++) this.w[i] += (-k * 2 * s * e[i] - 2 * Math.sqrt(k) * this.w[i]) * dt;
      this.q = Q.spin(this.q, this.w, dt);
    }

    // Brīvs kritiens ūdenī vai gaisā; floor = dibena augstums
    fall(dt, floor) {
      const n = 6, h = dt / n;
      for (let s = 0; s < n; s++) {
        const F = [0, 0, 0], T = [0, 0, 0];
        let wet = 0, lo = 1e9;
        for (const p of this.P) {
          const r = Q.rot(this.q, p.p), y = this.pos[1] + r[1], u = cross(this.w, r), v = [this.v[0] + u[0], this.v[1] + u[1], this.v[2] + u[2]], sp = Math.hypot(v[0], v[1], v[2]);
          const f = [0, -G * p.m, 0];
          if (y < 0) { const c = p.a * (3.4 * sp + 0.5); f[1] += G * FLOAT * p.m; f[0] -= c * v[0]; f[1] -= c * v[1]; f[2] -= c * v[2]; wet += p.a; }
          const pen = floor - (y - p.r);
          if (pen > 0) {
            const N = Math.max(0, 130 * pen - 7 * v[1]); f[1] += N;
            f[0] -= Math.min(5, N * 2) * v[0]; f[2] -= Math.min(5, N * 2) * v[2];
            if (!this.touched) { this.touched = true; this.hit = -v[1]; }
          }
          for (let k = 0; k < 3; k++) F[k] += f[k];
          const t = cross(r, f); for (let k = 0; k < 3; k++) T[k] += t[k];
          if (y < lo) { lo = y; this.low = [this.pos[0] + r[0], y, this.pos[2] + r[2]]; }
        }
        this.wet = wet;
        // leņķiskais paātrinājums objekta asīs
        const qi = [-this.q[0], -this.q[1], -this.q[2], this.q[3]], t = Q.rot(qi, T), I = this.I;
        const a = Q.rot(this.q, [I[0] * t[0] + I[1] * t[1] + I[2] * t[2], I[1] * t[0] + I[3] * t[1] + I[4] * t[2], I[2] * t[0] + I[4] * t[1] + I[5] * t[2]]);
        for (let k = 0; k < 3; k++) {
          this.v[k] += F[k] * h; this.w[k] = Math.max(-3, Math.min(3, (this.w[k] + a[k] * h) * (1 - 0.7 * h)));
          this.pos[k] += this.v[k] * h;
        }
        this.q = Q.spin(this.q, this.w, h);
      }
      const calm = this.touched && Math.hypot(...this.v) < 0.07 && Math.hypot(...this.w) < 0.25;
      this.rest = calm ? this.rest + dt : 0;
    }

    // Izceļ ar atsperi: pos tiecas uz mērķi, forma pagriežas izstādes leņķī.
    lift(dt, to, k) {
      for (let i = 0; i < 3; i++) {
        this.v[i] += (k * (to[i] - this.pos[i]) - 2 * Math.sqrt(k) * this.v[i]) * dt; this.pos[i] += this.v[i] * dt;
      }
      this.face(dt, k);
      let lo = 1e9, wet = 0;
      for (const p of this.P) { const r = Q.rot(this.q, p.p), y = this.pos[1] + r[1]; if (y < lo) { lo = y; this.low = [this.pos[0] + r[0], y, this.pos[2] + r[2]]; } if (y < 0) wet += p.a; }
      this.wet = wet;
    }
  };
})();
