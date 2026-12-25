// Zīmētājs: 3D lauks -> aina -> pilieni -> tvaiks -> gatavais kadrs.
(function () {
  'use strict';
  const LL = (window.LL = window.LL || {});
  const S = LL.shaders;

  // Kvalitātes pakāpes. Izšķirtspēju kadra laikā pielāgo atsevišķi (setScale).
  const TIERS = {
    high: { vox: 0.0100, steps: 72, bounce: 22, smoke: 400, vel: 144, jacobi: 16 },
    mid: { vox: 0.0150, steps: 64, bounce: 12, smoke: 256, vel: 96, jacobi: 10 },
    low: { vox: 0.0190, steps: 60, bounce: 0, smoke: 144, vel: 56, jacobi: 8 },
  };
  LL.MIST = { high: 1200, mid: 700, low: 320 }; // sīko burbuļu skaits
  const AREA = [-3.2, -5.0, 6.4, 6.4]; // viļņu laukums x, z, platums, dziļums

  class Renderer {
    constructor(canvas, gl, tier) {
      this.canvas = canvas; this.gl = gl; this.tierName = tier; this.q = TIERS[tier];
      const P = (n, v, f) => LL.program(gl, S[v], S[f], n);
      this.empty = gl.createVertexArray();
      this.p = {
        quad: P('quad', 'quadV', 'quadF'), cap: P('cap', 'capV', 'capF'), resolve: P('resolve', 'full', 'resolve'),
        wave: P('wave', 'full', 'wave'), adv: P('adv', 'full', 'fAdvect'), force: P('force', 'full', 'fForce'), div: P('div', 'full', 'fDiv'),
        press: P('press', 'full', 'fPress'), grad: P('grad', 'full', 'fGrad'), scene: P('scene', 'full', 'scene'), drop: P('drop', 'dropV', 'dropF'),
        taa: P('taa', 'full', 'taa'), down: P('down', 'full', 'down'), up: P('up', 'full', 'up'), post: P('post', 'full', 'post'), ladle: P('ladle', 'full', 'ladle'), flame: P('flame', 'full', 'flame'), shadow: P('shadow', 'full', 'shadow'), blur: P('blur', 'full', 'blur'),
      };
        this.nodeTex = LL.tex2D(gl, 1536, LL.MAX.NODES / 512, gl.RGBA32F, gl.RGBA, gl.FLOAT, gl.NEAREST);
      this.quadGeo = this.indexed(this.p.quad, 4, LL.MAX.QUADS * 8);
      this.capGeo = this.indexed(this.p.cap, 2, LL.MAX.CAPS * 4);
      this.dropGeo = this.drops(400 + LL.MIST[tier]); // pilieni un burbuļi, tad sīko burbuļu mākonis
      this.noise = this.makeNoise(48);
      this.wave = LL.pingpong(gl, 256, 256, gl.RG16F, gl.RG, gl.LINEAR);
      // Ēna ir galvenais, uz ko skatās: telefonā ar 320 zari saplūda. Datorā to izstiepj daudz lielāku, tāpēc tur punktu ir vairāk un izpludina mazāk.
      const big = tier === 'high', shN = big ? 1024 : 640; this.soft = big ? 0.6 : 1;
      this.shade = LL.pingpong(gl, shN, shN, gl.R16F, gl.RED, gl.LINEAR);
      this.scale = 1; this.hasForm = false;
      this.waveAcc = 0;
    }

    // Pirmo reizi lietots ēnotājs aiztur kadru, tāpēc tos iesilda pa vienam, kamēr kūst alva.
    warmUp() {
      this.cold = this.cold || Object.keys(this.p);
      if (this.cold.length) { this.p[this.cold.shift()].use(); return false; }
      return true;
    }
    // Vai visi ēnotāji gatavi (kompilējas fonā, ja pārlūks to prot)
    ready(names) { return (names || Object.keys(this.p)).every((n) => this.p[n].done()); }

    indexed(prog, n, bytes) {
      const gl = this.gl, vao = gl.createVertexArray(), buf = gl.createBuffer();
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, bytes, gl.DYNAMIC_DRAW);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribIPointer(0, n, gl.UNSIGNED_SHORT, 0, 0);
      gl.vertexAttribDivisor(0, 1);
      gl.bindVertexArray(null);
      return { vao, buf };
    }

    drops(max) {
      const gl = this.gl, vao = gl.createVertexArray(), buf = gl.createBuffer();
      this.dropData = new Float32Array(max * 8);
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, this.dropData.byteLength, gl.DYNAMIC_DRAW);
      for (let i = 0; i < 2; i++) {
        gl.enableVertexAttribArray(i);
        gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 32, i * 16);
        gl.vertexAttribDivisor(i, 1);
      }
      gl.bindVertexArray(null);
      return { vao, buf, max };
    }

    makeNoise(n) { // periodisks, nogludināts troksnis metāla virsmai
      const gl = this.gl, r = LL.rng(77), N = n * n * n;
      let a = new Float32Array(N * 4);
      for (let i = 0; i < a.length; i++) a[i] = r() - 0.5;
      const blur = (src, sx, sy, sz) => {
        const d = new Float32Array(src.length);
        for (let z = 0; z < n; z++) for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
          const i = (z * n * n + y * n + x) * 4;
          const p = (((z + sz) % n) * n * n + ((y + sy) % n) * n + ((x + sx) % n)) * 4, m = (((z - sz + n) % n) * n * n + ((y - sy + n) % n) * n + ((x - sx + n) % n)) * 4;
          for (let k = 0; k < 4; k++) d[i + k] = src[i + k] * 0.5 + (src[p + k] + src[m + k]) * 0.25;
        }
        return d;
      };
      for (let k = 0; k < 2; k++) a = blur(blur(blur(a, 1, 0, 0), 0, 1, 0), 0, 0, 1);
      let mx = 0;
      for (let i = 0; i < a.length; i++) mx = Math.max(mx, Math.abs(a[i]));
      const b = new Uint8Array(N * 4);
      for (let i = 0; i < a.length; i++) b[i] = Math.round((a[i] / mx * 0.5 + 0.5) * 255);
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_3D, t);
      gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGBA8, n, n, n, 0, gl.RGBA, gl.UNSIGNED_BYTE, b);
      gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      for (const w of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) gl.texParameteri(gl.TEXTURE_3D, w, gl.REPEAT);
      return t;
    }

    // 3D lauks formas kastei
    allocVolume(form) {
      const gl = this.gl, vox = this.q.vox;
      const dim = [0, 1, 2].map((k) => Math.ceil((form.max[k] - form.min[k]) / vox / 8) * 8);
      const key = dim.join() + vox;
      this.min = form.min;
      if (this.vol && this.vol.key === key) return;
      this.freeVolume();
      const cols = Math.max(1, Math.min(dim[2], Math.floor(Math.sqrt(dim[2] * dim[1] / dim[0])) || 1)), rows = Math.ceil(dim[2] / cols);
      const levels = 5;
      const mk = (f, mips) => {
        const t = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_3D, t);
        gl.texStorage3D(gl.TEXTURE_3D, mips, f, dim[0], dim[1], dim[2]);
        gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MIN_FILTER, mips > 1 ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        for (const w of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) gl.texParameteri(gl.TEXTURE_3D, w, gl.CLAMP_TO_EDGE);
        return t;
      };
      const D = mk(gl.R16F, levels), A = mk(gl.RG16F, 1), fbos = [];
      for (let z = 0; z < dim[2]; z++) {
        const f = gl.createFramebuffer();
        gl.bindFramebuffer(gl.FRAMEBUFFER, f);
        gl.framebufferTextureLayer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, D, 0, z);
        gl.framebufferTextureLayer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT1, A, 0, z);
        gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
        fbos.push(f);
      }
      this.vol = { key, dim, cols, D, A, fbos, atlas: LL.target(gl, cols * dim[0], rows * dim[1], gl.RGBA16F, gl.RGBA, gl.NEAREST) };
    }
    freeVolume() {
      const gl = this.gl, v = this.vol;
      if (!v) return;
      gl.deleteTexture(v.D); gl.deleteTexture(v.A); v.fbos.forEach((f) => gl.deleteFramebuffer(f)); v.atlas.free();
      this.vol = null;
    }

    updateVolume(form) {
      const gl = this.gl, v = this.vol, vox = this.q.vox, band = vox * 3.0, K = 1 / (vox * 0.7);
      const layers = this.q.vox < 0.011 ? 32 : 26;
      gl.disable(gl.DEPTH_TEST);
      gl.bindTexture(gl.TEXTURE_2D, this.nodeTex);
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
      const rows = Math.max(1, Math.ceil(form.nNodes / 512));
      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 1536, rows, gl.RGBA, gl.FLOAT, form.nodes);
      gl.bindFramebuffer(gl.FRAMEBUFFER, v.atlas.fbo);
      gl.viewport(0, 0, v.atlas.w, v.atlas.h);
      gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, band]);
      gl.enable(gl.BLEND);
      gl.blendEquationSeparate(gl.FUNC_ADD, gl.MIN);
      gl.blendFunc(gl.ONE, gl.ONE);
      const draw = (prog, geo, data, n, layers) => {
        if (!n) return;
        const u = prog.use();
        gl.uniform1i(u.tNodes, 0); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.nodeTex);
        gl.uniform3fv(u.uMin, this.min); gl.uniform1f(u.uVox, vox); gl.uniform3iv(u.uDim, v.dim); gl.uniform1i(u.uCols, v.cols);
        gl.uniform1f(u.uBand, band); gl.uniform1f(u.uK, K); if (u.uHole) gl.uniform1f(u.uHole, form.holeSize);
        gl.bindVertexArray(geo.vao);
        gl.bindBuffer(gl.ARRAY_BUFFER, geo.buf);
        gl.bufferSubData(gl.ARRAY_BUFFER, 0, data);
        gl.drawArraysInstanced(gl.TRIANGLES, 0, 6 * layers, n);
      };
      draw(this.p.quad, this.quadGeo, form.quads.subarray(0, form.nQuads * 4), form.nQuads, layers);
      draw(this.p.cap, this.capGeo, form.caps.subarray(0, form.nCaps * 2), form.nCaps, layers + 12);
      gl.disable(gl.BLEND);
      gl.blendEquation(gl.FUNC_ADD);

      const u = this.p.resolve.use();
      gl.bindVertexArray(this.empty);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, v.atlas.tex);
      gl.uniform1i(u.tAtlas, 0); gl.uniform3iv(u.uDim, v.dim); gl.uniform1i(u.uCols, v.cols); gl.uniform1f(u.uK, K); gl.uniform1f(u.uBand, band);
      gl.viewport(0, 0, v.dim[0], v.dim[1]);
      for (let z = 0; z < v.dim[2]; z++) {
        gl.bindFramebuffer(gl.FRAMEBUFFER, v.fbos[z]);
        gl.uniform1i(u.uZ, z);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      }
      gl.bindTexture(gl.TEXTURE_3D, v.D);
      gl.generateMipmap(gl.TEXTURE_3D);
      this.hasForm = form.nNodes > 0;
      const lo = [9, 9, 9], hi = [-9, -9, -9], N = form.nodes, m = vox * 4; // formas kaste ar resnumu un rezervi saplūdumiem
      for (let i = 0; i < form.nNodes; i++) for (let k = 0; k < 3; k++) { const x = N[i * 12 + k], r = N[i * 12 + 3] + m; if (x - r < lo[k]) lo[k] = x - r; if (x + r > hi[k]) hi[k] = x + r; }
      this.lo = lo.map((x, k) => Math.max(x, this.min[k])); this.hi = hi.map((x, k) => Math.min(x, this.min[k] + v.dim[k] * vox));
    }

    resize(cssW, cssH, dpr) {
      this.css = [cssW, cssH]; this.dpr = dpr;
      const w = Math.round(cssW * dpr), h = Math.round(cssH * dpr);
      if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; }
      this.setScale(this.scale, true);
      const asp = cssW / cssH, gl = this.gl;
      if (this.steamAsp !== asp) {
        this.steamAsp = asp;
        if (this.vel) { this.vel.free(); this.dye.free(); this.prs.free(); this.divT.free(); }
        const sz = (n) => (asp > 1 ? [Math.round(n * asp / 8) * 8, n] : [Math.round(n / 8) * 8, Math.round(n / asp)]);
        const v = sz(this.q.vel), d = sz(this.q.smoke);
        this.vel = LL.pingpong(gl, v[0], v[1], gl.RG16F, gl.RG, gl.LINEAR);
        this.prs = LL.pingpong(gl, v[0], v[1], gl.R16F, gl.RED, gl.NEAREST);
        this.divT = LL.target(gl, v[0], v[1], gl.R16F, gl.RED, gl.NEAREST);
        this.dye = LL.pingpong(gl, d[0], d[1], gl.RG16F, gl.RG, gl.LINEAR);
      }
    }

    // Ainas izšķirtspēja attiecībā pret ekrānu.
    setScale(s, force) {
      if (!force && Math.abs(s - this.scale) < 0.01) return;
      this.scale = s;
      const gl = this.gl, w = Math.max(64, Math.round(this.canvas.width * s)), h = Math.max(64, Math.round(this.canvas.height * s));
      if (this.rt && this.rt.w === w && this.rt.h === h) return;
      if (this.rt) { this.rt.free(); this.hist.free(); this.bloom.forEach((b) => { b.a.free(); }); }
      this.rt = LL.target(gl, w, h, gl.RGBA16F, gl.RGBA, gl.LINEAR, true);
      this.hist = LL.pingpong(gl, w, h, gl.RGBA16F, gl.RGBA, gl.LINEAR); this.histOk = false;
      this.bloom = [];
      let bw = w, bh = h;
      for (let i = 0; i < 5; i++) {
        bw = Math.max(4, bw >> 1); bh = Math.max(4, bh >> 1);
        this.bloom.push({ a: LL.target(gl, bw, bh, gl.RGBA16F, gl.RGBA, gl.LINEAR) });
      }
    }

    pass(prog, target, tex, set) {
      const gl = this.gl, u = prog.use();
      gl.bindFramebuffer(gl.FRAMEBUFFER, target ? target.fbo : null);
      gl.viewport(0, 0, target ? target.w : this.canvas.width, target ? target.h : this.canvas.height);
      let i = 0;
      for (const n in tex) { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, tex[n].tex || tex[n]); if (u[n]) gl.uniform1i(u[n], i); i++; }
      if (set) set(u, i);
      gl.bindVertexArray(this.empty);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }

    stepWaves(dt, src) {
      const gl = this.gl;
      this.waveAcc = Math.min(this.waveAcc + dt, 0.05);
      const h = 1 / 110;
      while (this.waveAcc > h) {
        this.waveAcc -= h;
        this.pass(this.p.wave, this.wave.write, { tW: this.wave.read }, (u) => {
          gl.uniform2f(u.uTexel, 1 / 256, 1 / 256); gl.uniform4fv(u.uArea, AREA); gl.uniform1f(u.uDamp, 0.9945);
          gl.uniform1i(u.uN, Math.min(12, src.length));
          if (src.length) gl.uniform4fv(u.uSrc, new Float32Array(src.slice(0, 12).flat()));
        });
        this.wave.swap();
      }
    }

    // src: [{x,y,r,d,vx,vy,h}] ekrāna koordinātēs 0..1, y uz augšu
    stepSteam(dt, src, water, time) {
      const gl = this.gl, asp = this.steamAsp, v = this.vel, d = this.dye;
      const n = Math.min(10, src.length), A = new Float32Array(40), B = new Float32Array(40);
      for (let i = 0; i < n; i++) { const s = src[i]; A.set([s.x, s.y, s.r, s.d], i * 4); B.set([s.vx, s.vy, s.h || 0, 0], i * 4); }
      const base = (u, t) => { gl.uniform2f(u.uTexel, 1 / t.w, 1 / t.h); gl.uniform1f(u.uAspect, asp); gl.uniform1f(u.uDt, dt); if (u.uTime) gl.uniform1f(u.uTime, time); };
      const adv = (dst, field, fade, dye) => {
        this.pass(this.p.adv, dst.write, { tV: field, tS: dst.read }, (u) => {
          base(u, v); gl.uniform1f(u.uFade, fade); gl.uniform1i(u.uDye, dye); gl.uniform1i(u.uN, n); gl.uniform1f(u.uWater, water);
          gl.uniform4fv(u.uSrc, A); gl.uniform4fv(u.uPush, B);
        });
        dst.swap();
      };
      adv(v, v.read, 1, 0);
      this.pass(this.p.force, v.write, { tV: v.read, tDye: d.read }, (u) => { base(u, v); gl.uniform1f(u.uSwirl, 0.30 * v.h / 100); gl.uniform1f(u.uLift, 0.34); });
      v.swap();
      this.pass(this.p.div, this.divT, { tV: v.read }, (u) => base(u, v));
      for (let i = 0; i < this.q.jacobi; i++) { this.pass(this.p.press, this.prs.write, { tP: this.prs.read, tDiv: this.divT }, (u) => base(u, v)); this.prs.swap(); }
      this.pass(this.p.grad, v.write, { tP: this.prs.read, tV: v.read }, (u) => base(u, v));
      v.swap();
      adv(d, v.read, Math.exp(-dt * 0.95), 1);
    }

    // Uzņem vienu mierīgu kadru citā izmērā un atjauno ekrānu, pirms pārlūks paspēj to parādīt.
    snapshot(w, h, state, use) {
      const c = this.canvas, w0 = c.width, h0 = c.height, s0 = this.scale, q0 = this.q, frames = this.tierName === 'low' ? 12 : 20;
      this.q = Object.assign({}, q0, { bounce: Math.max(16, q0.bounce), steps: Math.max(60, q0.steps) });
      c.width = w; c.height = h; this.setScale(1, true); this.histOk = false; this.smoke = 0;
      for (let i = 0; i < frames; i++) this.draw(state);
      use(c);
      this.q = q0; this.smoke = 1; c.width = w0; c.height = h0; this.setScale(s0, true); this.histOk = false;
    }

    light(u, s) {
      const gl = this.gl;
      gl.uniform3fv(u.uGlowPos, s.glowPos); gl.uniform1f(u.uGlow, s.glow); gl.uniform1f(u.uTime, s.time % 1000);
      gl.uniform1f(u.uCandle, s.candle); gl.uniform3fv(u.uCandleDir, s.candleDir);
    }

    place(u, s) {
      const gl = this.gl;
      gl.uniformMatrix3fv(u.uM, false, s.M); gl.uniform3fv(u.uPos, s.pos);
      if (u.uC) gl.uniform3fv(u.uC, s.C);
      if (u.uWall) gl.uniform1f(u.uWall, s.wall);
      if (u.uLamp) gl.uniform4fv(u.uLamp, s.lamp);
      if (u.uShArea) gl.uniform4fv(u.uShArea, s.shArea);
    }

    jitter() { // apakšpikseļa nobīde laika izlīdzināšanai
      const k = (this.tickN = (this.tickN || 0) + 1) % 8 + 1, h = (i, b) => { let f = 1, x = 0; while (i > 0) { f /= b; x += f * (i % b); i = Math.floor(i / b); } return x - 0.5; };
      return [h(k, 2), h(k, 3)];
    }
    steady(s) {
      const gl = this.gl, rt = this.rt;
      this.pass(this.p.taa, this.hist.write, { tS: rt, tH: this.hist.read }, (u) => {
        const o = this.prev || s, dy = s.slide - o.slide, p0 = o.pos.map((x, i) => x - dy * o.M[i * 3 + 1]); // slide: ceļot forma iztaisnojas, tāpēc tās punkti iepriekšējā kadrā bija zemāk
        gl.uniform1f(u.uMix, this.histOk ? 0.13 : 1);
        gl.uniform3fv(u.uCam, s.cam); gl.uniform4fv(u.uView, s.view); gl.uniform3fv(u.uCam0, o.cam); gl.uniform4fv(u.uView0, o.view);
        this.place(u, s); gl.uniformMatrix3fv(u.uM0, false, o.M); gl.uniform3fv(u.uPos0, p0);
      });
      this.prev = s;
      this.hist.swap(); this.histOk = true;
      // Ātri pilieni nāk pēc izlīdzināšanas, lai tie paliek asi un bez astēm.
      gl.bindFramebuffer(gl.READ_FRAMEBUFFER, this.hist.read.fbo); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, rt.fbo);
      gl.blitFramebuffer(0, 0, rt.w, rt.h, 0, 0, rt.w, rt.h, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    }

    // Uzkaršanas skats: tikai liesma un kausiņš, jo lielais ainas ēnotājs vēl gatavojas.
    drawWarm(s) {
      const gl = this.gl, rt = this.rt;
      gl.bindFramebuffer(gl.FRAMEBUFFER, rt.fbo); gl.viewport(0, 0, rt.w, rt.h);
      gl.depthMask(true); gl.clearColor(0, 0, 0, 0); gl.clearDepth(1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      this.drawLadle(s, 14, s.view[3] / rt.h / s.cam[2], this.jitter());
      gl.disable(gl.DEPTH_TEST);
      this.steady(s);
      this.finish(s, rt);
    }

    drawLadle(s, far, pix, jit) {
      const gl = this.gl, rt = this.rt, L = s.ladle, v = s.view, px = (x) => ((x - v[0]) / v[2] + 0.5) * rt.w, py = (y) => (1 - (v[1] - y) / v[3]) * rt.h;
      // tikai kausiņa apkaime, lai pārējais ekrāns neko nemaksā
      const x0 = Math.max(0, Math.floor(px(L.x + 0.2 - 0.45))), y0 = Math.max(0, Math.floor(py(L.y - 0.27)));
      if (!s.fire) { gl.enable(gl.SCISSOR_TEST); gl.scissor(x0, y0, Math.max(0, rt.w - x0), Math.max(0, rt.h - y0)); }
      if (s.fire > 0) {
        gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.ONE, gl.ONE, gl.ZERO, gl.ONE);
        this.pass(this.p.flame, rt, {}, (u) => {
          gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_3D, this.noise); gl.uniform1i(u.tNoise, 0);
          gl.uniform4fv(u.uView, s.view); gl.uniform4f(u.uL, L.x + LL.Ladle.SHAPE.LIP, L.y, 0, 0); gl.uniform1f(u.uFire, s.fire); gl.uniform1f(u.uTime, s.time % 1000);
        });
        gl.enable(gl.DEPTH_TEST);
      }
      gl.depthFunc(gl.LEQUAL); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
      this.pass(this.p.ladle, rt, {}, (u) => {
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_3D, this.noise); gl.uniform1i(u.tNoise, 0);
        this.light(u, s);
        gl.uniform3fv(u.uCam, s.cam); gl.uniform4f(u.uView, v[0] + jit[0] / rt.w * v[2], v[1] + jit[1] / rt.h * v[3], v[2], v[3]);
        const c = Math.cos(L.th), n = Math.sin(L.th);
        gl.uniform4f(u.uL, L.x + LL.Ladle.SHAPE.LIP, L.y, c, n); gl.uniform3f(u.uLiq, L.level - 0.13 * (1 - Math.min(1, s.melt * 1.3)), L.slosh, (L.empty ? 0.35 : 1) * s.heat); gl.uniform1f(u.uMelt, s.melt); gl.uniform1f(u.uFire, s.fire);
        gl.uniform1f(u.uFar, far); gl.uniform1f(u.uPix, pix); gl.uniform1i(u.uSteps, 60);
      });
      gl.disable(gl.BLEND); gl.disable(gl.SCISSOR_TEST);
    }

    castShadow(s) {
      const gl = this.gl, v = this.vol, vox = this.q.vox, n = this.shade.w, e = this.soft / n;
      this.pass(this.p.shadow, this.shade.write, {}, (u) => {
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_3D, v.D); gl.uniform1i(u.tD, 0);
        gl.uniform3fv(u.uMin, this.min); gl.uniform3f(u.uSize, v.dim[0] * vox, v.dim[1] * vox, v.dim[2] * vox); gl.uniform1f(u.uVox, vox); gl.uniform1i(u.uSteps, 110);
        this.place(u, s);
      });
      this.shade.swap();
      for (const d of [[e, 0], [0, e]]) { this.pass(this.p.blur, this.shade.write, { tS: this.shade.read }, (u) => gl.uniform2fv(u.uDir, d)); this.shade.swap(); }
    }

    draw(s) {
      const gl = this.gl, v = this.vol, rt = this.rt;
      const pix = s.view[3] / rt.h / s.cam[2], far = 14, jit = this.jitter();
      gl.disable(gl.BLEND);
      gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.ALWAYS); gl.depthMask(true);
      if (s.candle > 0 && this.hasForm) { gl.disable(gl.DEPTH_TEST); this.castShadow(s); gl.enable(gl.DEPTH_TEST); }
      this.pass(this.p.scene, rt, { tW: this.wave.read, tSh: this.shade.read }, (u, i) => {
        const bind = (loc, t) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_3D, t); gl.uniform1i(loc, i); i++; };
        bind(u.tD, v.D); bind(u.tA, v.A); bind(u.tNoise, this.noise);
        this.light(u, s);
        gl.uniform3fv(u.uCam, s.cam); gl.uniform4fv(u.uView, s.view); gl.uniform4fv(u.uArea, AREA); gl.uniform1f(u.uCalm, s.calm);
        gl.uniform3fv(u.uMin, this.min); gl.uniform3f(u.uSize, v.dim[0] * this.q.vox, v.dim[1] * this.q.vox, v.dim[2] * this.q.vox);
        gl.uniform1f(u.uVox, this.q.vox); gl.uniform1f(u.uBand, this.q.vox * 3.0); gl.uniform3fv(u.uLo, this.lo); gl.uniform3fv(u.uHi, this.hi);
        this.place(u, s); gl.uniform1f(u.uFloor, s.floor); gl.uniform1f(u.uRad, s.rad);
        gl.uniform1f(u.uPix, pix); gl.uniform1i(u.uSteps, this.q.steps); gl.uniform1i(u.uBounce, this.q.bounce); gl.uniform1i(u.uRays, 2); gl.uniform1i(u.uTaps, 4); gl.uniform2f(u.uJit, jit[0] / rt.w, jit[1] / rt.h);
        gl.uniform1f(u.uHas, this.hasForm ? 1 : 0); gl.uniform1f(u.uFar, far);
        const L = s.ladle, on = L && (L.air || L.hit > 0);
        gl.uniform1f(u.uJetR, on ? 1 : 0); gl.uniform1f(u.uShow, s.show);
        if (on) { gl.uniform4fv(u.uJ, L.out); gl.uniform2fv(u.uJY, L.span); gl.uniform2fv(u.uJB, L.bound); gl.uniform1f(u.uTop, L.top); gl.uniform1f(u.uBot, L.bot); }
      });
      if (s.ladle && s.ladle.y < s.view[1] + 0.3) this.drawLadle(s, far, pix, jit);
      gl.disable(gl.DEPTH_TEST);

      this.steady(s);
      gl.bindFramebuffer(gl.FRAMEBUFFER, rt.fbo); gl.viewport(0, 0, rt.w, rt.h);
      gl.enable(gl.DEPTH_TEST);
      if (s.nDrops) {
        gl.depthFunc(gl.LEQUAL); gl.depthMask(false);
        gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        const u = this.p.drop.use();
        this.light(u, s);
        gl.uniform3fv(u.uCam, s.cam); gl.uniform4fv(u.uView, s.view); gl.uniform1f(u.uFar, far); gl.uniform1f(u.uPix, pix);
        gl.bindVertexArray(this.dropGeo.vao); gl.bindBuffer(gl.ARRAY_BUFFER, this.dropGeo.buf);
        gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.dropData.subarray(0, s.nDrops * 8));
        gl.drawArraysInstanced(gl.TRIANGLES, 0, 6, s.nDrops);
        gl.disable(gl.BLEND);
      }
      gl.disable(gl.DEPTH_TEST);
      this.finish(s, rt);
    }

    // Kvēles oreols, tvaiks un krāsas: kopīgs uzkaršanai un galvenajai ainai.
    finish(s, lit) {
      const gl = this.gl, rt = this.rt;

      // kvēles oreols
      let src = lit;
      this.bloom.forEach((b, i) => { this.pass(this.p.down, b.a, { tS: src }, (u) => { gl.uniform2f(u.uTexel, 0.5 / b.a.w, 0.5 / b.a.h); gl.uniform1f(u.uCut, i ? 0 : 0.95); }); src = b.a; });
      gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
      for (let i = this.bloom.length - 1; i > 0; i--) {
        const a = this.bloom[i].a, d = this.bloom[i - 1].a;
        this.pass(this.p.up, d, { tS: a }, (u) => { gl.uniform2f(u.uTexel, 1 / a.w, 1 / a.h); gl.uniform1f(u.uGain, 0.8); });
      }
      gl.disable(gl.BLEND);

      this.pass(this.p.post, null, { tS: lit, tB: this.bloom[0].a, tDye: this.dye.read }, (u, i) => {
        gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_3D, this.noise); gl.uniform1i(u.tNoise, i);
        gl.uniform2f(u.uDyeTexel, 1 / this.dye.w, 1 / this.dye.h); gl.uniform1f(u.uAspect, this.steamAsp); gl.uniform1f(u.uTime, s.time % 100);
        gl.uniform3fv(u.uGlowUv, s.glowUv); gl.uniform1f(u.uSharp, 0.35); gl.uniform2f(u.uTexel, 1 / rt.w, 1 / rt.h); gl.uniform1f(u.uSmoke, this.smoke === undefined ? 1 : this.smoke);
      });
    }
  }

  LL.Renderer = Renderer;
  LL.TIERS = TIERS;
})();
