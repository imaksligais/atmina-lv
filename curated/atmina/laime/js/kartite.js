// Laimes kartīte: gatavā forma un laimes teksts vienā bildē, ko nosūtīt vai saglabāt.
(function () {
  'use strict';
  const LL = (window.LL = window.LL || {});
  const $ = (id) => document.getElementById(id);
  const NAME = 'mana-laime-2027.png', FONT = '"Source Serif 4", Georgia, serif';

  // Formāti: teksta josla kartītes augstuma daļās. Stāstam augša un apakša paliek brīva lietotnes pogām.
  const FORMATS = { post: { w: 1080, h: 1350, top: 0.665, room: 0.2, foot: 0.925 }, story: { w: 1080, h: 1920, top: 0.745, room: 0.12, foot: 0.888 } };

  // Adrese bildē: tikai no īstās vietnes, nevis no diska vai izmēģinājuma servera.
  LL.address = (l) => (l.protocol !== 'https:' || /^(localhost|[\d.]+)(:|$)/.test(l.host) ? '' : (l.host + l.pathname).replace(/^www\./, '').replace(/(\/|\/index\.html|\.html)$/, ''));

  const link = () => { const a = LL.address(location); return a && 'https://' + a; }; // spiežama saite; no diska vai izmēģinājuma servera tās nav

  // Tas pats zīmējums gan kadrā, gan gatavajā bildē, tāpēc teksts sakrīt.
  function write(g, k, text) {
    const site = LL.address(location), foot = k.h * k.foot - (site ? 50 : 0); // mazās rindas: virs adreses paliek vieta
    const top = k.h * k.top, room = Math.min(k.h * k.room, foot - 52 - top), f = fit(g, text, k.w * 0.82, room * 0.72); // gaiss virs un zem teksta
    g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.fillStyle = '#e2e4e9';
    let y = top + (room - f.lines.length * f.lh) / 2 + f.size * 0.92;
    for (const l of f.lines) { g.fillText(l, k.w / 2, y); y += f.lh; }
    g.font = `400 36px ${FONT}`; g.fillStyle = '#a4abb5';
    g.fillText('Mana laime 2027. gadam', k.w / 2, foot);
    if (site) g.fillText(site, k.w / 2, k.h * k.foot);
  }

  function wrap(g, text, width) {
    const lines = [''];
    for (const w of text.split(/\s+/)) {
      const t = lines[lines.length - 1], n = t ? t + ' ' + w : w;
      if (g.measureText(n).width <= width || !t) lines[lines.length - 1] = n; else lines.push(w);
    }
    return lines;
  }
  // Lielākais burtu izmērs, ar kādu teksts ietilpst; vārdus nelauž, un rindas ir līdzīgi garas.
  function fit(g, text, width, height) {
    for (let size = 96; ; size -= 4) {
      g.font = `400 ${size}px ${FONT}`;
      let lines = wrap(g, text, width);
      for (let w = width - 20; w > width * 0.3; w -= 20) { const l = wrap(g, text, w); if (l.length > lines.length || l.some((x) => g.measureText(x).width > w)) break; lines = l; }
      const lh = size * 1.2;
      if (((lines.length * lh <= height || size <= 32) && lines.every((l) => g.measureText(l).width <= width)) || size <= 12) return { size, lines, lh };
    }
  }

  LL.FORMATS = FORMATS;
  LL.Card = class {
    // shoot(platums, augstums, zīmē) uzņem formu un nodod attēlu funkcijai
    constructor(shoot) {
      this.shoot = shoot;
      this.dlg = $('kartite'); this.img = $('kartites-bilde'); this.canvas = document.createElement('canvas');
      const send = $('sutit'), save = $('saglabat'), copy = $('kopet'), url = $('saite');
      this.touch = matchMedia('(pointer: coarse)').matches;
      send.addEventListener('click', () => this.send());
      save.addEventListener('click', () => this.save());
      copy.addEventListener('click', () => this.copy());
      url.addEventListener('click', async () => {
        try { await navigator.clipboard.writeText(link()); url.textContent = 'Nokopēts'; } catch (e) { url.textContent = 'Neizdevās'; }
      });
      $('aizvert').addEventListener('click', () => this.dlg.close());
      this.dlg.addEventListener('click', (e) => { if (e.target === this.dlg) this.dlg.close(); });
      this.copyBtn = copy; this.sendBtn = send; this.saveBtn = save; this.linkBtn = url;
      copy.hidden = this.touch || !(navigator.clipboard && window.ClipboardItem);
      // Instagram, Facebook un citu lietotņu iebūvētais pārlūks lejupielādi neatbalsta.
      this.inApp = /FBA[NV]|FB_IAB|Instagram|Messenger|TikTok|musical_ly|Snapchat|; wv\)/.test(navigator.userAgent)
        || (/iPhone|iPad/.test(navigator.userAgent) && !/Safari\//.test(navigator.userAgent));
      $('ka-saglabat').textContent = /Android/.test(navigator.userAgent) ? 'Lai saglabātu bildi, atver lapu pārlūkā Chrome' : 'Turi bildi, lai to saglabātu';
    }

    // Teksts kadrā, pirms attēls ir uzņemts.
    preview(canvas, format, text) {
      const k = FORMATS[format];
      canvas.width = k.w; canvas.height = k.h;
      write(canvas.getContext('2d'), k, text);
    }

    // wanted: vai cilvēks bildi vēl gaida, kad tā gatava
    async open(text, format, wanted) {
      if (this.busy) return;
      this.busy = true;
      try { await this.make(text, format); if (wanted()) this.dlg.showModal(); } finally { this.busy = false; }
    }
    async make(text, format) {
      const k = FORMATS[format], c = this.canvas, g = c.getContext('2d');
      c.width = k.w; c.height = k.h; this.img.style.setProperty('--a', k.w / k.h);
      this.shoot(k.w, k.h, (img) => g.drawImage(img, 0, 0, k.w, k.h));
      write(g, k, text);
      this.img.alt = `Laimes kartīte. ${text}${/[.?!…]$/.test(text) ? '' : '.'} Mana laime 2027. gadam.`;
      this.copyBtn.textContent = 'Kopēt bildi'; this.saveBtn.textContent = 'Saglabāt bildi';
      this.file = new Promise((ok) => c.toBlob((b) => ok(new File([b], NAME, { type: 'image/png' })), 'image/png'));
      this.linkBtn.textContent = 'Kopēt saiti'; this.linkBtn.hidden = this.touch || !navigator.clipboard || !link();
      const x = (this.ready = await this.file);
      // Sūtīšanas poga parādās tikai tur, kur telefons tiešām prot sūtīt bildi.
      const share = this.touch && navigator.canShare && navigator.canShare({ files: [x] });
      this.sendBtn.hidden = !share;
      this.saveBtn.hidden = this.inApp; $('ka-saglabat').hidden = !this.inApp || share;
      // Īsts attēls, nevis audekls: telefonā to var paturēt un saglabāt. Drošības noteikumi atļauj data:, ne blob:.
      this.img.src = await new Promise((ok) => { const r = new FileReader(); r.onload = () => ok(r.result); r.readAsDataURL(x); });
      await this.img.decode().catch(() => {});
    }
    async send() {
      const bare = { files: [this.ready], title: 'Mana laime 2027. gadam' }, full = { ...bare, text: 'Izlej savu laimi: ' + link() };
      try { await navigator.share(link() && navigator.canShare(full) ? full : bare); } catch (e) { if (e.name !== 'AbortError') this.save(); }
    }
    async save() {
      const url = URL.createObjectURL(await this.file), a = document.createElement('a');
      a.href = url; a.download = NAME; a.click();
      this.saveBtn.textContent = 'Saglabāts';
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    }
    async copy() {
      try { await navigator.clipboard.write([new ClipboardItem({ 'image/png': this.file })]); this.copyBtn.textContent = 'Nokopēts'; }
      catch (e) { this.copyBtn.textContent = 'Neizdevās, saglabā bildi'; }
    }
  };
})();
