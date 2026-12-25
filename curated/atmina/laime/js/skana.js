// Skaņa sākas tikai pēc pieskāriena. Trieciens, šņākoņa un iznirstošais metāls ir ieraksti mapē audio/; sprakšķus un visu, kas nepaspēj ielādēties, sintezē no trokšņa.
(function () {
  'use strict';
  const LL = (window.LL = window.LL || {});
  // Katram brīdim vairāki varianti; divreiz pēc kārtas viens un tas pats neskan. Failu maina kopā ar nosaukumu, citādi pārlūks patur veco.
  const FILES = { strike: ['trieciens-0', 'trieciens-1', 'trieciens-2', 'trieciens-3'], pour: ['snakona-1', 'snakona-2'], rise: ['iznirst-0', 'iznirst-1', 'iznirst-2'] };
  const PAD = 0.3, LOOP = 4.5; // šņākoņas cilpa: malās pa PAD sekundēm tā paša, tāpēc savienojumu nedzird arī tad, ja kodeks failu mazliet nobīda
  const BASE = new URL('../audio/', document.currentScript.src).href;
  LL.Sound = class {
    constructor() {
      this.on = true; this.ctx = null; this.bufs = {}; this.last = {}; this.raw = {};
      const net = navigator.connection;
      if (!(net && net.saveData)) for (const n of Object.values(FILES).flat()) this.raw[n] = fetch(BASE + n + '.m4a').then((r) => (r.ok ? r.arrayBuffer() : null)).catch(() => null);
    }
    // Atkodē, tiklīdz ir gan fails, gan dzinējs.
    decode() {
      for (const n in this.raw) this.raw[n].then((b) => b && new Promise((ok, no) => this.ctx.decodeAudioData(b, ok, no)).then((x) => { this.bufs[n] = x; })).catch(() => {});
      this.raw = {};
    }
    pick(kind) {
      const all = FILES[kind].filter((n) => this.bufs[n]), other = all.filter((n) => n !== this.last[kind]), from = other.length ? other : all;
      return (this.last[kind] = from[(Math.random() * from.length) | 0]);
    }
    // Ieraksts ar nedaudz citu augstumu katru reizi
    play(name, v, from = 0, len = 0, spread = 0.06) {
      const c = this.ctx, s = c.createBufferSource(), g = c.createGain(), t = c.currentTime;
      s.buffer = this.bufs[name]; s.playbackRate.value = 1 + (Math.random() * 2 - 1) * spread; g.gain.value = v;
      s.connect(g); g.connect(this.master);
      if (len) { g.gain.setValueAtTime(v, t + len * 0.8); g.gain.linearRampToValueAtTime(0, t + len); s.start(t, from, len + 0.1); } else s.start(t, from);
      return { s, g };
    }
    // Pēc cilvēka pieskāriena: tikai iedarbina jau sagatavoto. Telefonā pārlūks skaņu atļauj, pirkstu paceļot, nevis pieskaroties.
    start() {
      this.wanted = true;
      if (!this.on || !this.ctx) return;
      if (!this.live) { this.live = true; this.src.start(); }
      if (this.ctx.state !== 'running') this.ctx.resume(); // iPhone pēc zvana stāvoklis ir "interrupted"
    }
    // Lapa paslēpta: čūkstoņa nedrīkst turpināties kabatā.
    sleep(v) { if (this.live) this.ctx[v ? 'suspend' : 'resume'](); }
    // Sagatavo klusumā pirms liešanas, jo dzinēja izveide aiztur kadru par ~100 ms.
    prepare() {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC || this.ctx) return;
      if (navigator.audioSession) navigator.audioSession.type = 'playback'; // citādi iPhone klusuma slēdzis apklusina visu lapu; klusumam ir lapas poga
      const c = (this.ctx = new AC()), n = c.sampleRate * 3, b = c.createBuffer(1, n, c.sampleRate), d = b.getChannelData(0);
      let low = 0;
      for (let i = 0; i < n; i++) {
        const w = Math.random() * 2 - 1;
        low = low * 0.97 + w * 0.03;
        d[i] = w * 0.6 + low * 3 + (Math.random() < 0.0009 ? w * 2.5 : 0); // sīki sprakšķi
      }
      const src = (this.src = c.createBufferSource());
      src.buffer = b; src.loop = true;
      const chain = (type, f, q) => {
        const x = c.createBiquadFilter(), g = c.createGain();
        x.type = type; x.frequency.value = f; x.Q.value = q; g.gain.value = 0;
        src.connect(x); x.connect(g); g.connect(this.master);
        return { x, g };
      };
      this.master = c.createGain(); this.master.gain.value = 0.55; this.master.connect(c.destination);
      this.decode();
      this.hiss = chain('bandpass', 5200, 0.6);
      this.body = chain('bandpass', 420, 0.9);
      // Nospiests, kamēr alva vēl kusa: sāk, tiklīdz dzinējs gatavs un pārlūks atļauj, negaidot atlaišanu.
      if (this.wanted) c.resume().then(() => this.start()).catch(() => {});
    }
    // Trieciens: zems būkšķis, šņāciens un sprakšķu bars. Tikai tad, ja skaņa jau ir atļauta.
    strike(k) {
      if (!this.live || !this.on) return;
      const c = this.ctx, t = c.currentTime, o = c.createOscillator(), g = c.createGain();
      o.frequency.setValueAtTime(170, t); o.frequency.exponentialRampToValueAtTime(52, t + 0.16);
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.55 * k, t + 0.008); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.26);
      o.connect(g); g.connect(this.master); o.start(t); o.stop(t + 0.3);
      const take = this.pick('strike');
      if (take) { o.frequency.cancelScheduledValues(t); o.frequency.setValueAtTime(110, t); o.frequency.exponentialRampToValueAtTime(48, t + 0.16); this.play(take, 1.25 * Math.min(1.05, k)); return; } // ierakstā jau ir viss, dzinējs pieliek tikai zemo grūdienu
      this.rush = k; this.struck = t;
      for (let i = 0; i < 7; i++) this.crackle((0.9 - 0.08 * i) * k, 0.015 + 0.03 * i + Math.random() * 0.03);
    }
    // Metāls atduras pret trauka dibenu: īss, dobjš klakšķis zem ūdens.
    land(k) {
      if (!this.live || !this.on) return;
      const c = this.ctx, t = c.currentTime;
      for (const [f, v, d] of [[118, 0.34, 0.14], [640, 0.05, 0.09], [1530, 0.022, 0.16]]) {
        const o = c.createOscillator(), g = c.createGain();
        o.frequency.setValueAtTime(f * 1.12, t); o.frequency.exponentialRampToValueAtTime(f, t + 0.04);
        g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(v * k, t + 0.005); g.gain.exponentialRampToValueAtTime(0.0001, t + d);
        o.connect(g); g.connect(this.master); o.start(t); o.stop(t + d + 0.02);
      }
    }
    // Viens sprakšķis: īss trokšņa grauds, katru reizi citā augstumā.
    crackle(v, after = 0) {
      if (!this.live || !this.on) return;
      const c = this.ctx, t = c.currentTime + after;
      if (!after && t - (this.lastPop || -1) < 0.022) return;
      if (!after) this.lastPop = t;
      const s = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain(), len = 0.012 + Math.random() * 0.03;
      s.buffer = this.src.buffer; f.type = 'bandpass'; f.frequency.value = 900 + Math.random() * Math.random() * 5200; f.Q.value = 1.6;
      g.gain.setValueAtTime(1.7 * v, t); g.gain.exponentialRampToValueAtTime(0.0008, t + len);
      s.connect(f); f.connect(g); g.connect(this.master); s.start(t, Math.random() * 2.8, len + 0.01);
    }
    // Alva iznirst: viena mīksta ūdens notecēšana. Ierakstā tālāk ir arī pilieni un dūkoņa, tāpēc ņem tikai sākumu; vieta, garums, augstums un tembrs katru reizi citi.
    rise() {
      if (!this.live || !this.on) return;
      const take = this.pick('rise'); if (!take) return;
      const c = this.ctx, t = c.currentTime, len = 0.8 + Math.random() * 0.7, p = this.play(take, 0, Math.random() * 0.25, 0, 0.16), f = c.createBiquadFilter(), g = p.g.gain;
      f.type = 'lowpass'; f.Q.value = 0.5; f.frequency.setValueAtTime(1800 + Math.random() * 1600, t); f.frequency.exponentialRampToValueAtTime(600, t + len);
      p.s.disconnect(); p.s.connect(f); f.connect(p.g);
      g.setValueAtTime(0, t); g.linearRampToValueAtTime(0.5 + Math.random() * 0.15, t + 0.09); g.setTargetAtTime(0, t + 0.12, len * 0.3); p.s.stop(t + len * 1.6);
    }
    // Šņākoņa turas tieši tik ilgi, cik līst: cilpa, kuras skaļumu vada strūkla. Nākamajam lējumam cits variants.
    sizzle(v) {
      const t = this.ctx.currentTime;
      if (!this.loop && v > 0.03) { const take = this.pick('pour'); if (!take) return false; const p = this.play(take, 0, 0, 0, 0.05); p.s.loop = true; p.s.loopStart = PAD; p.s.loopEnd = PAD + LOOP; this.loop = p; }
      if (!this.loop) return FILES.pour.some((n) => this.bufs[n]);
      this.loop.g.gain.setTargetAtTime(v, t, 0.09);
      if (v > 0.01) this.heard = t; else if (t - this.heard > 0.8) { this.loop.s.stop(); this.loop = null; }
      return true;
    }
    set(v) {
      this.on = v;
      if (this.ctx) this.master.gain.setTargetAtTime(v ? 0.55 : 0, this.ctx.currentTime, 0.05);
      if (v && this.live) this.start();
    }
    // flow: strūkla ūdenī, heat: cik vēl karsts
    update(flow, heat) {
      if (!this.live) return;
      const t = this.ctx.currentTime, rush = this.rush ? this.rush * Math.exp(-(t - this.struck) * 4.5) : 0;
      const real = this.sizzle(0.95 * flow + 0.25 * heat) ? 0.25 : 1; // ieraksta šņākoņa pamatā, sintezētā tikai sajaucas klāt
      this.hiss.g.gain.setTargetAtTime((0.16 * flow + 0.07 * heat) * real + 0.34 * rush, t, rush > 0.4 ? 0.015 : 0.09);
      this.hiss.x.frequency.setTargetAtTime(3000 + 3200 * Math.max(flow, heat * 0.6), t, 0.15);
      this.body.g.gain.setTargetAtTime(0.22 * flow, t, 0.08);
    }
  };
})();
