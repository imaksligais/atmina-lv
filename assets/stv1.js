/* stv1.js — statistikas rādītāja lapas grafiks (CSP-drošs ārējais skripts).
 *
 * Lasa #stat-detail JSON: vienmērīga laika ass (trūkstošs periods = null),
 * gatavi LV teksti tooltipam un notikumi. Pārskata lapai (statistika.html)
 * skripts nav vajadzīgs — tās mazie grafiki ir SVG pašā HTML.
 * Atkarīgs no Chart.js (assets/chart.min.js), kas ielādēts sinhroni PIRMS šī
 * skripta (tāpēc DOMContentLoaded uz init pietiek).
 */
(function () {
  'use strict';

  var detailEl = document.getElementById('stat-detail');
  if (!detailEl) return;

  var DATA = JSON.parse(detailEl.textContent);
  var EVENTS = DATA.events;
  var PHONE = window.matchMedia('(max-width: 600px)');

  var cssVar = function (n) {
    return getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  };

  // LV skaitļu pieraksts asij: «−40 000», «5,1» (kā Python _lv_number).
  // toLocaleString('lv-LV') četrciparu skaitļus negrupē, tāpēc ar roku.
  var lvNum = function (v) {
    var parts = String(Math.abs(Math.round(v * 100) / 100)).split('.');
    var whole = parts[0].replace(/\B(?=(\d{3})+$)/g, '\u00a0');
    return (v < 0 ? '\u2212' : '') + whole + (parts[1] ? ',' + parts[1] : '');
  };

  var chart = null;
  var activeCategories = new Set(EVENTS.map(function (e) { return e.category; }));
  var highlighted = null;
  var start = 0; // redzamā perioda pirmais indekss

  var buttons = document.querySelectorAll('.stat-range-btn');
  var chips = document.querySelectorAll('.stat-event-chip');
  var items = document.querySelectorAll('.stat-event-legend-item');

  EVENTS.forEach(function (e) { e.index = DATA.periods.indexOf(e.period); });

  var inRange = function (e) { return e.index >= start; };
  var isShown = function (e) { return inRange(e) && activeCategories.has(e.category); };

  var startFor = function (years) {
    return years ? Math.max(0, DATA.periods.length - 1 - years * DATA.per_year) : 0;
  };

  var buildAnnotations = function () {
    var colors = {
      crisis: cssVar('--red'), policy: cssVar('--yellow'), elections: cssVar('--accent'),
      milestone: cssVar('--green'), government: cssVar('--orange'),
    };
    // Žetoni ir #rrggbb, tāpēc caurspīdīgumu pieliek ar diviem cipariem galā.
    var border = cssVar('--bg');
    var out = {};
    // Vairāku veidu notikumi vienā punktā (gada datos — viss gads): punkts ir
    // neitrāls, citādi virsējais izskatītos pēc vienīgā.
    var kinds = {};
    EVENTS.filter(isShown).forEach(function (e) {
      (kinds[e.index] = kinds[e.index] || new Set()).add(e.category);
    });
    EVENTS.forEach(function (evt, i) {
      if (!isShown(evt)) return;
      var on = highlighted === i;
      var dim = highlighted !== null && !on;
      var x = evt.index - start;
      out['line' + i] = {
        type: 'line', xMin: x, xMax: x, borderColor: colors[evt.category] + (on ? 'C0' : dim ? '15' : '40'),
        borderWidth: on ? 1.5 : 1, borderDash: [3, 3],
      };
      out['pt' + i] = {
        type: 'point', xValue: x, yValue: evt.y, radius: on ? 8 : 5,
        backgroundColor: (!on && kinds[evt.index].size > 1 ? cssVar('--text-muted') : colors[evt.category])
          + (dim ? '40' : ''),
        borderColor: border, borderWidth: 2,
      };
    });
    return out;
  };

  var render = function () {
    var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var color = cssVar('--accent');
    var periods = DATA.periods.slice(start);
    var sparse = DATA.per_year === 1;
    if (chart) chart.destroy();
    chart = new Chart(document.getElementById('main-chart').getContext('2d'), {
      type: 'line',
      data: {
        labels: DATA.names.slice(start),
        datasets: [{
          data: DATA.values.slice(start), spanGaps: true,
          borderColor: color, borderWidth: 2, fill: false, tension: 0,
          pointRadius: sparse ? 2.5 : 0, pointHoverRadius: 5, pointBackgroundColor: color,
          pointBorderColor: cssVar('--bg'), pointBorderWidth: 1, clip: false,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        // Labā atkāpe, lai pēdējais punkts nav nogriezts pie malas.
        layout: {padding: {right: 12, top: 8}},
        plugins: {
          legend: {display: false},
          // clip:false — pēdējā gada notikuma punkts pie labās malas
          // netiek nogriezts uz pusēm.
          annotation: {clip: false, annotations: buildAnnotations()},
          tooltip: {
            backgroundColor: cssVar('--tooltip-bg'),
            titleColor: cssVar('--text'), bodyColor: cssVar('--text'),
            footerColor: cssVar('--text-soft'),
            borderColor: cssVar('--tooltip-border'), borderWidth: 1,
            cornerRadius: 6, padding: 12, displayColors: false,
            titleFont: {weight: '600', size: 12}, bodyFont: {size: 14},
            footerFont: {size: 12, weight: '400'}, footerMarginTop: 8,
            callbacks: {
              label: function (item) { return DATA.texts[item.dataIndex + start]; },
              footer: function (found) {
                if (!found.length) return '';
                return EVENTS.filter(function (e) {
                  return isShown(e) && e.index === found[0].dataIndex + start;
                }).map(function (e) { return e.text; });
              },
            },
          },
        },
        scales: {
          x: {
            ticks: {
              color: cssVar('--text-muted'), font: {size: 12}, maxRotation: 0,
              autoSkip: false, padding: 8,
              // Tikai gadi, pie katra gada pirmā perioda; ik pēc 1/2/5 gadiem.
              callback: function (value) {
                var p = periods[value];
                if (!/^\d{4}(M01|Q1)?$/.test(p)) return null;
                var years = periods.length / DATA.per_year;
                var room = PHONE.matches ? 6 : 13;
                var step = years <= room ? 1 : years <= room * 2 ? 2 : 5;
                var year = Number(p.slice(0, 4));
                return year % step === 0 ? String(year) : null;
              },
            },
            grid: {display: false},
            border: {color: cssVar('--chart-axis')},
          },
          y: {
            ticks: {color: cssVar('--text-muted'), font: {size: 12}, maxTicksLimit: 7, callback: lvNum},
            grid: {
              drawTicks: false,
              // Nulles līnija redzama: tur virziens maina nozīmi.
              color: function (ctx) {
                return ctx.tick && ctx.tick.value === 0 ? cssVar('--border-strong') : cssVar('--chart-grid');
              },
            },
            border: {display: false},
          },
        },
        interaction: {intersect: false, mode: 'index'},
        animation: reduce ? false : {duration: 300},
      },
    });
  };

  // Saraksts un skaitļi čipos rāda tikai to, kas ir redzamajā periodā.
  var syncEvents = function () {
    items.forEach(function (item) {
      item.hidden = !isShown(EVENTS[parseInt(item.dataset.evtIdx, 10)]);
    });
    chips.forEach(function (chip) {
      var cat = chip.dataset.cat;
      var n = EVENTS.filter(function (e) { return e.category === cat && inRange(e); }).length;
      chip.querySelector('.chip-n').textContent = String(n);
      chip.hidden = n === 0;
    });
    var section = document.querySelector('.stat-events');
    if (section) section.hidden = !EVENTS.some(isShown);
  };

  var redrawEvents = function () {
    if (!chart) return;
    chart.options.plugins.annotation.annotations = buildAnnotations();
    chart.update('none');
  };

  var highlight = function (idx) {
    if (highlighted === idx) return;
    highlighted = idx;
    redrawEvents();
  };

  buttons.forEach(function (btn) {
    if (btn.getAttribute('aria-pressed') === 'true') start = startFor(Number(btn.dataset.years));
    btn.addEventListener('click', function () {
      buttons.forEach(function (b) {
        b.classList.toggle('active', b === btn);
        b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      });
      start = startFor(Number(btn.dataset.years));
      syncEvents();
      render();
    });
  });

  chips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      var cat = chip.dataset.cat;
      var on = !activeCategories.has(cat);
      if (on) activeCategories.add(cat); else activeCategories.delete(cat);
      chip.classList.toggle('active', on);
      chip.setAttribute('aria-pressed', on ? 'true' : 'false');
      syncEvents();
      redrawEvents();
    });
  });

  items.forEach(function (item) {
    var idx = parseInt(item.dataset.evtIdx, 10);
    item.addEventListener('mouseenter', function () { highlight(idx); });
    item.addEventListener('mouseleave', function () { highlight(null); });
  });

  var init = function () { syncEvents(); render(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
  document.addEventListener('atmina:themechange', render);
})();
