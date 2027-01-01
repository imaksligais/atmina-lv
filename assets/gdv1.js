// gdv1.js — gada lapa (gads.html.j2). Stingra CSP: nekāda inline JS.
// Bez JS strādā viss saturs: punkts ved uz profilu, frakcija uz partijas lapu,
// mēneša nosaukums uz mēnesi. Šis fails pieliek:
//   1) zāle: pieskāriens tuvākajam deputātam rāda, kas tas ir; frakcijas rinda izgaismo tās vietas;
//   2) mēnešu skala atver mēnesi;
//   3) balsojuma zāle: pieskāriens rāda deputāta balsi, frakcijas rinda izgaismo tās balsis.
(function () {
  'use strict';
  var root = document.querySelector('.gd');
  if (!root) return;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }
  // Tuvākais punkts: telefonā punkts ir mazāks par pirkstu.
  // Mēra redzamo vietu, tāpēc der arī tad, kad punkti vēl slīd.
  function nearest(dots, e) {
    var best = null, dist = Infinity;
    dots.forEach(function (d) {
      var b = d.node.getBoundingClientRect();
      if (!b.width) return;
      var q = Math.hypot(b.left + b.width / 2 - e.clientX, b.top + b.height / 2 - e.clientY);
      // Punkta platums, bet ne mazāk par 22 px.
      if (q < dist && q < Math.max(22, b.width)) { dist = q; best = d; }
    });
    return best;
  }

  // ── 1. Zāle ──
  var hall = root.querySelector('.gd-hall');
  if (hall) (function () {
    var svg = hall.querySelector('svg');
    var pick = root.querySelector('.gd-pick');
    var hint = pick.textContent;
    var s14 = hall.querySelector('#gd-s14'), s15 = hall.querySelector('#gd-s15');
    var when = [hall.querySelector('.gd-when-14').textContent, hall.querySelector('.gd-when-15').textContent]
      .map(function (w) { return w.replace(' ', '\u00a0'); });
    var side = function () { return s14.checked ? 0 : 1; };
    var deps = Array.prototype.map.call(svg.querySelectorAll('.gd-dep'), function (a) {
      var css = a.style;
      return {
        node: a, name: a.dataset.name, photo: a.dataset.photo, href: a.getAttribute('href'),
        f: [a.dataset.f14 || '', a.dataset.f15 || ''],
        x: function () { return parseFloat(css.getPropertyValue(side() ? '--x1' : '--x0')); },
        y: function () { return parseFloat(css.getPropertyValue(side() ? '--y1' : '--y0')); }
      };
    });
    var rows = Array.prototype.map.call(root.querySelectorAll('.gd-table tbody tr'), function (tr) {
      var link = tr.querySelector('.gd-fac a');
      return {
        tr: tr, key: tr.dataset.f, name: tr.dataset.name, control: link || tr.querySelector('.gd-fac > span:last-child'),
        href: link ? link.getAttribute('href') : '', color: tr.querySelector('.gd-key').getAttribute('style')
      };
    });
    var dep = null, row = null, intro = 0;

    function present() { return deps.filter(function (d) { return d.f[side()]; }); }
    function rove(target) {
      deps.forEach(function (d) { d.node.setAttribute('tabindex', d === target ? '0' : '-1'); });
    }
    function show(parts) {
      pick.textContent = '';
      parts.forEach(function (p) { if (p) pick.appendChild(p); });
    }
    function words(title, note) {
      var w = el('span', 'gd-pick-text');
      w.appendChild(el('b', '', title));
      w.appendChild(el('span', 'gd-note', note));
      return w;
    }
    function more(href, text) {
      if (!href) return null;
      var a = el('a', 'brief-more', text);
      a.href = href;
      return a;
    }
    function draw() {
      var s = side();
      hall.classList.toggle('has-lit', !!row);
      rows.forEach(function (r) { r.control.setAttribute('aria-pressed', String(r === row)); r.tr.classList.toggle('is-on', r === row); });
      deps.forEach(function (d) {
        d.node.classList.toggle('is-lit', !!row && d.f[s] === row.key);
        d.node.classList.toggle('is-on', d === dep);
      });
      if (dep) {
        var img = null;
        if (dep.photo) { img = el('img'); img.src = dep.photo; img.alt = ''; img.width = 48; img.height = 48; }
        show([img, words(dep.name, when.map(function (w, i) {
          return w + ' ' + (dep.f[i] || 'sastāvā nav');
        }).join(', ')), more(dep.href, 'Profils')]);
      } else if (row) {
        var mine = deps.filter(function (d) { return d.f[s] === row.key; });
        var both = mine.filter(function (d) { return d.f[1 - s]; }).length;
        var plural = window.atminaLvPlural || function (n, a, b) { return n === 1 ? a : b; };
        var key = el('span', 'gd-key');
        key.setAttribute('style', row.color);
        show([key, words(row.name, mine.length + ' ' + plural(mine.length, 'deputāts', 'deputāti')
          + ' ' + when[s] + ', no tiem ' + when[1 - s] + ' sastāvā ' + (both ? (s ? 'bija ' : 'ir ') + both : 'nav neviena')),
          more(row.href, 'Partijas lapa')]);
      } else {
        show([document.createTextNode(hint)]);
      }
    }
    function select(d) {
      dep = d === dep ? null : d;
      if (dep) { row = null; rove(dep); }
      draw();
    }
    function toggleRow(r) {
      row = r === row ? null : r;
      dep = null;
      // Frakcija, kuras šajā Saeimā nav, pārslēdz zāli uz to, kurā tā ir.
      if (row && !present().some(function (d) { return d.f[side()] === row.key; })) {
        (side() ? s14 : s15).checked = true;
        rove(present()[0]);
      }
      draw();
      // Telefonā saraksts ir zem zāles: parāda, kas tajā mainījās.
      if (row) svg.scrollIntoView({ block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    }
    svg.addEventListener('click', function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault();
      // Klikšķis no tastatūras (Enter) nenes koordinātas.
      var a = e.target.closest('.gd-dep');
      var hit = e.detail === 0 && a ? deps.find(function (d) { return d.node === a; }) : nearest(present(), e);
      if (hit) select(hit); else if (dep) select(dep); else if (row) toggleRow(row);
    });
    svg.addEventListener('keydown', function (e) {
      var step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
      if (!step) return;
      var list = present().sort(function (a, b) { return Math.atan2(-b.y(), b.x()) - Math.atan2(-a.y(), a.x()); });
      var i = list.findIndex(function (d) { return d.node === document.activeElement; });
      var next = list[(i + step + list.length) % list.length];
      e.preventDefault();
      rove(next);
      next.node.focus({ preventScroll: true });
      if (next !== dep) select(next);
    });
    [s14, s15].forEach(function (r) {
      r.addEventListener('change', function () {
        clearTimeout(intro);
        if (row && !present().some(function (d) { return d.f[side()] === row.key; })) row = null;
        rove(dep && dep.f[side()] ? dep : present()[0]);
        draw();
      });
    });
    rows.forEach(function (r) {
      r.control.setAttribute('role', 'button');
      r.control.setAttribute('tabindex', '0');
      r.tr.addEventListener('click', function (e) {
        if (e.ctrlKey || e.metaKey || e.shiftKey) return;
        e.preventDefault();
        toggleRow(r);
      });
      r.control.addEventListener('keydown', function (e) {
        if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); toggleRow(r); }
      });
    });
    root.classList.add('is-live');
    // Pirmajā skatā zāle pati pāriet no 14. uz 15. Saeimu. Pārslēdzas īstais
    // slēdzis, tāpēc paraksts, skaitļi un vārdi vienmēr atbilst redzamajam.
    if (s15.checked && !location.hash && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      hall.classList.add('is-still');
      s14.checked = true;
      svg.getBoundingClientRect();
      requestAnimationFrame(function () { requestAnimationFrame(function () { hall.classList.remove('is-still'); }); });
      intro = setTimeout(function () {
        s15.checked = true;
        s15.dispatchEvent(new Event('change', { bubbles: true }));
      }, 1100);
      // Kas pats sāk spiest, tam vairs nekas nepārslēdzas.
      root.addEventListener('pointerdown', function () { clearTimeout(intro); }, { once: true });
      root.addEventListener('keydown', function () { clearTimeout(intro); }, { once: true });
    }
    rove(present()[0]);
    draw();
  })();

  // ── 2. Mēnešu skala ──
  function openTarget() {
    var t = /^#menesis-\d+$/.test(location.hash) && document.getElementById(location.hash.slice(1));
    if (t) t.open = true;
  }
  window.addEventListener('hashchange', openTarget);
  root.querySelectorAll('.gd-scale a').forEach(function (a) {
    a.addEventListener('click', function () { document.getElementById(a.hash.slice(1)).open = true; });
  });
  openTarget();

  // ── 3. Balsojumu zāles ──
  root.querySelectorAll('.gd-vote').forEach(function (vote) {
    var out = vote.querySelector('.gd-ballot');
    var hint = out.textContent;
    var dots = [];
    vote.querySelectorAll('.vote-seats').forEach(function (svg) {
      var mine = Array.prototype.map.call(svg.querySelectorAll('circle'), function (c) {
        var t = c.querySelector('title');
        var text = t ? t.textContent : 'Vietai nav ieraksta';
        // Mūsu paraksts aizstāj pārlūka uzpeldošo.
        if (t) t.remove();
        return { node: c, text: text };
      });
      dots = dots.concat(mine);
      svg.addEventListener('click', function (e) {
        var hit = nearest(mine, e);
        if (!hit) return;
        e.preventDefault();
        var on = !hit.node.classList.contains('is-on');
        dots.forEach(function (d) { d.node.classList.toggle('is-on', on && d.text === hit.text && d.node.ownerSVGElement === svg); });
        out.textContent = on ? hit.text : hint;
        out.classList.toggle('is-picked', on);
      });
    });
    vote.querySelectorAll('.vp-table tbody tr').forEach(function (tr) {
      var mark = '(' + tr.querySelector('th').textContent + '):';
      if (!dots.some(function (d) { return d.text.indexOf(mark) > 0; })) return;
      tr.classList.add('is-pick');
      var th = tr.querySelector('th');
      th.tabIndex = 0;
      th.addEventListener('keydown', function (e) {
        if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); tr.click(); }
      });
      tr.addEventListener('click', function () {
        var on = !tr.classList.contains('is-on');
        vote.querySelectorAll('.vp-table .is-on').forEach(function (o) { o.classList.remove('is-on'); });
        tr.classList.toggle('is-on', on);
        dots.forEach(function (d) { d.node.classList.toggle('is-dim', on && d.text.indexOf(mark) < 0); });
      });
    });
  });
})();
