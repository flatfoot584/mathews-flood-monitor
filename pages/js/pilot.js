(function () {
  'use strict';
  var NS = 'http://www.w3.org/2000/svg';
  var P = JSON.parse(document.getElementById('pilot-data').textContent);
  var G = JSON.parse(document.getElementById('pilot-geo').textContent);
  var OFF = P.gauge.datum_offset_navd88_minus_mllw_ft;
  var STALE_MIN = 90;
  var PER_FT = P.estimate.inches_per_foot, PM = P.estimate.plus_minus_in;
  // Rough height of the gauge level above a road's lowest dip (inches). Same formula as pilot_zone.water_above_low_point_in.
  function waterIn(level, invert) { return Math.max(0, (level - invert) * PER_FT); }
  function range(inches) {
    var lo = Math.max(0, Math.round(inches - PM)), hi = Math.round(inches + PM);
    return lo + '\u2013' + hi + ' in';
  }
  function band(inches) { return inches <= 0 ? 0 : inches < 6 ? 1 : inches < 18 ? 2 : 3; }
  var BAND_COLOR = ['#1d5f94', '#d97706', '#dc2626', '#7f1d1d'];
  var roads = P.roads.slice().sort(function (a, b) { return a.reached_at_mllw_ft - b.reached_at_mllw_ft; });
  var nowMs = Date.now();

  function el(tag, attrs, text, ns) {
    var node = ns ? document.createElementNS(NS, tag) : document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    if (text !== undefined) node.textContent = text;
    return node;
  }
  function $(id) { return document.getElementById(id); }
  function when(iso) {
    var d = new Date(iso);
    if (isNaN(d)) return 'unknown time';
    return d.toLocaleString('en-US', { timeZone: 'America/New_York', weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) + ' Eastern';
  }
  function age(iso) {
    var m = (nowMs - new Date(iso).getTime()) / 60000;
    if (isNaN(m)) return null;
    return m;
  }
  function ageText(m) {
    if (m === null) return 'unknown age';
    if (m < 90) return Math.max(0, Math.round(m)) + ' minutes old';
    if (m < 2880) return Math.round(m / 60) + ' hours old';
    return Math.round(m / 1440) + ' days old';
  }
  function reached(level) {
    return roads.filter(function (r) { return level >= r.reached_at_mllw_ft; });
  }

  // ---- map ----
  var map = $('pilot-map');
  map.setAttribute('viewBox', '0 0 ' + G.image.width + ' ' + G.image.height);
  map.appendChild(el('image', { href: G.image.file, width: G.image.width, height: G.image.height, style: 'image-rendering:pixelated' }, undefined, true));
  function poly(points, attrs) {
    attrs.points = points.map(function (q) { return q[0] + ',' + q[1]; }).join(' ');
    attrs.fill = 'none';
    return el('polyline', attrs, undefined, true);
  }
  G.other_roads.forEach(function (p) { map.appendChild(poly(p, { stroke: '#64748b', 'stroke-width': 1.4, 'stroke-dasharray': '4 3' })); });
  var segs = [];
  roads.forEach(function (r) {
    (G.streets[r.name] || []).forEach(function (p) {
      var line = poly(p, { 'stroke-width': 3, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
      var tip = el('title', {}, '', true);
      line.appendChild(tip);
      map.appendChild(line);
      segs.push({ node: line, tip: tip, road: r });
    });
  });

  // ---- road table ----
  var tbody = document.querySelector('#pilot-roads tbody');
  var rows = roads.map(function (r) {
    var tr = el('tr'); tr.appendChild(el('td', {}, r.name));
    tr.appendChild(el('td', {}, r.reached_at_mllw_ft.toFixed(1) + ' ft'));
    var st = el('td'); tr.appendChild(st); tbody.appendChild(tr);
    var est = el('td'); tr.appendChild(est);
    return { state: st, est: est };
  });

  var slider = $('pilot-level');
  function update() {
    var level = parseFloat(slider.value);
    var hit = reached(level).length;
    var deepest = 0;
    segs.forEach(function (s) {
      var inches = waterIn(level, s.road.reached_at_mllw_ft);
      s.node.setAttribute('stroke', BAND_COLOR[band(inches)]);
      s.tip.textContent = s.road.name + ': ' + (inches > 0 ? 'about ' + range(inches) + ' of water above its lowest dip (rough estimate, unverified)' : 'not reached at this level');
    });
    roads.forEach(function (r, i) {
      var inches = waterIn(level, r.reached_at_mllw_ft);
      if (inches > deepest) deepest = inches;
      rows[i].state.textContent = inches > 0 ? 'could be reached' : 'not reached';
      rows[i].state.className = inches > 0 ? 'hit' : 'no';
      rows[i].est.textContent = inches > 0 ? range(inches) : '';
    });
    $('pilot-level-mllw').textContent = level.toFixed(2);
    $('pilot-level-navd').textContent = (level + OFF).toFixed(2);
    $('pilot-count').textContent = hit + ' of ' + roads.length;
    $('pilot-count-note').textContent = hit
      ? 'Deepest rough estimate: about ' + range(deepest) + ' of water above a road\u2019s lowest dip. Unverified.'
      : 'No assessed road is reached at this level. This does not mean other places are dry.';
  }
  slider.addEventListener('input', update);

  // ---- measured level ----
  var obs = P.observation;
  var obsAge = obs.available ? age(obs.time_utc) : null;
  var obsStale = !obs.available || obsAge === null || obsAge > STALE_MIN;
  if (obs.available) {
    $('pilot-now').textContent = obs.stage_mllw_ft.toFixed(2) + ' ft';
    $('pilot-now-note').textContent = 'above MLLW. Measured ' + when(obs.time_utc) + ' (' + ageText(obsAge) + ')';
  } else {
    $('pilot-now').textContent = 'Unavailable';
    $('pilot-now-note').textContent = 'No current gauge reading. Conditions here are unknown.';
  }

  // ---- forecast ----
  var fc = P.forecast;
  var hours = (fc.available ? fc.hours : []).filter(function (h) { return new Date(h.time_utc).getTime() >= nowMs - 3600000; });
  var fcStale = !fc.available || !hours.length;
  var peak = null;
  hours.forEach(function (h) { if (!peak || h.stage_mllw_ft > peak.stage_mllw_ft) peak = h; });
  if (!fcStale) {
    $('pilot-fc').textContent = 'peak ' + peak.stage_mllw_ft.toFixed(1) + ' ft';
    $('pilot-fc-note').textContent = 'around ' + when(peak.time_utc) + '. NWS forecast issued ' + when(fc.issued_at_utc) + '. ' +
      (peak.roads_reached ? peak.roads_reached + ' assessed road' + (peak.roads_reached === 1 ? '' : 's') + ' could be reached at the peak; deepest rough estimate about ' + range(peak.road_estimates[0].water_above_low_point_in) + '.'
                          : 'No assessed road is reached at the peak. This does not mean other places are dry.');
  } else {
    $('pilot-fc').textContent = 'Unavailable';
    $('pilot-fc-note').textContent = 'No current forecast for this gauge. Do not assume conditions will stay calm.';
  }

  // ---- forecast chart (Chart.js, loaded from assets/chart.umd.min.js) ----
  function clock(ms, withDay) {
    return new Date(ms).toLocaleString('en-US', withDay ? { timeZone: 'America/New_York', weekday: 'short', hour: 'numeric' } : { timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit' });
  }
  if (!fcStale) {
    var ftbody = document.querySelector('#pilot-hours tbody');
    hours.forEach(function (h) {
      var tr = el('tr');
      tr.appendChild(el('td', {}, when(h.time_utc)));
      tr.appendChild(el('td', {}, h.stage_mllw_ft.toFixed(1) + ' ft'));
      tr.appendChild(el('td', {}, String(h.roads_reached)));
      tr.appendChild(el('td', {}, h.roads_reached ? range(h.deepest_estimate_in) : ''));
      ftbody.appendChild(tr);
    });
    if (typeof Chart === 'undefined') {
      $('pilot-chart').parentNode.hidden = true;  // chart library unavailable: the hour-by-hour table below still has every number
    } else {
      var pts = hours.map(function (h) { return { x: new Date(h.time_utc).getTime(), y: h.stage_mllw_ft, h: h }; });
      var t0 = pts[0].x, t1 = pts[pts.length - 1].x;
      var top = Math.max(4.2, Math.ceil(peak.stage_mllw_ft + 0.3));
      var datasets = [{ label: 'NWS forecast (ft MLLW)', data: pts, borderColor: '#1d5f94', backgroundColor: '#1d5f94', borderWidth: 2, pointRadius: 0, pointHoverRadius: 6, tension: 0.2, order: 1 }];
      if (obs.available && !obsStale) {
        var ot = new Date(obs.time_utc).getTime();
        if (ot >= t0 && ot <= t1) datasets.push({ label: 'Latest measurement', data: [{ x: ot, y: obs.stage_mllw_ft }], borderColor: '#0f172a', backgroundColor: '#0f172a', pointRadius: 5, pointHoverRadius: 7, showLine: false, order: 0 });
      }
      [['action', 'NWS action stage', '#a16207'], ['minor', 'NWS minor flood stage', '#c2410c'], ['moderate', 'NWS moderate flood stage', '#b91c1c'], ['major', 'NWS major flood stage', '#7f1d1d']].forEach(function (n) {
        var v = P.thresholds_mllw_ft[n[0]];
        if (v > top) return;
        datasets.push({ label: n[1] + ' (' + v.toFixed(1) + ' ft)', data: [{ x: t0, y: v }, { x: t1, y: v }], borderColor: n[2], borderDash: [5, 4], borderWidth: 1, pointRadius: 0, pointHitRadius: 0, hoverRadius: 0, order: 2, isStage: true });
      });
      var chartInstance = new Chart($('pilot-chart'), {
        type: 'line',
        data: { datasets: datasets },
        options: {
          responsive: true, maintainAspectRatio: false, animation: false,
          parsing: false,
          interaction: { mode: 'nearest', axis: 'x', intersect: false },
          scales: {
            x: { type: 'linear', min: t0, max: t1,
              afterBuildTicks: function (scale) {
                var ticks = [], step = 6 * 3600000;
                for (var t = t0; t <= t1; t += step) ticks.push({ value: t });
                scale.ticks = ticks;
              },
              ticks: { callback: function (v) { return clock(v, true); }, maxRotation: 0 } },
            y: { min: 0, max: top, title: { display: true, text: 'ft above MLLW' } }
          },
          plugins: {
            legend: { position: 'bottom', labels: { boxWidth: 14, font: { size: 11 }, } },
            tooltip: {
              filter: function (item) { return !item.dataset.isStage; },
              callbacks: {
                title: function (items) { return when(items[0].raw.x); },
                label: function (item) { return item.dataset.label + ': ' + item.raw.y.toFixed(2) + ' ft MLLW (' + (item.raw.y + OFF).toFixed(2) + ' ft NAVD88)'; },
                afterBody: function (items) {
                  var h = items[0].raw.h;
                  if (!h) return '';
                  return [h.roads_reached ? h.roads_reached + ' assessed road' + (h.roads_reached === 1 ? '' : 's') + ' could be reached; deepest rough estimate about ' + range(h.deepest_estimate_in) + ' (unverified)' : 'No assessed road reached. This does not mean other places are dry.',
                    'Click to show this level on the map.'];
                }
              }
            }
          },
          onClick: function (evt) {
            var hit = chartInstance.getElementsAtEventForMode(evt, 'nearest', { axis: 'x', intersect: false }, true).filter(function (e) { return chartInstance.data.datasets[e.datasetIndex].isStage !== true; });
            if (!hit.length) return;
            var p = chartInstance.data.datasets[hit[0].datasetIndex].data[hit[0].index];
            setLevel(p.y);
            var m = $('pilot-map');
            if (m && m.scrollIntoView) m.scrollIntoView({ behavior: 'smooth', block: 'center' });
          }
        }
      });
    }
  } else {
    $('pilot-chart-wrap').hidden = true;
  }

  // ---- freshness banner ----
  var genAge = age(P.generated_at_utc);
  var warnings = [];
  if (genAge === null || genAge > STALE_MIN) warnings.push('This page was last updated ' + ageText(genAge) + '. What it shows may be out of date.');
  if (obsStale && obs.available) warnings.push('The gauge reading is ' + ageText(obsAge) + '. Do not treat it as current.');
  if (fcStale) warnings.push('There is no current forecast for this gauge.');
  var box = $('pilot-fresh');
  if (warnings.length) {
    box.hidden = false;
    warnings.forEach(function (w) { box.appendChild(el('p', {}, w)); });
  }
  $('pilot-updated').textContent = 'Page data prepared ' + when(P.generated_at_utc) + ' (' + ageText(genAge) + ').';

  // ---- presets ----
  function setLevel(v) { slider.value = Math.min(parseFloat(slider.max), Math.max(0, v)); update(); }
  document.querySelectorAll('[data-level]').forEach(function (b) {
    b.addEventListener('click', function () {
      var k = b.getAttribute('data-level');
      if (k === 'now') { if (obs.available) setLevel(obs.stage_mllw_ft); }
      else if (k === 'peak') { if (peak) setLevel(peak.stage_mllw_ft); }
      else setLevel(parseFloat(k));
    });
  });
  var start = (!obsStale && obs.available) ? obs.stage_mllw_ft : (peak ? peak.stage_mllw_ft : 1);
  setLevel(start);
}());
