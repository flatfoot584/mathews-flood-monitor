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

  // ---- forecast chart ----
  var chart = $('pilot-chart');
  if (!fcStale) {
    var W = 640, H = 170, L = 38, R = 8, T = 10, B = 24;
    var top = Math.max(4.2, Math.ceil(peak.stage_mllw_ft + 0.3));
    var t0 = new Date(hours[0].time_utc).getTime(), t1 = new Date(hours[hours.length - 1].time_utc).getTime();
    var x = function (t) { return L + (t - t0) / Math.max(1, t1 - t0) * (W - L - R); };
    var y = function (v) { return T + (1 - v / top) * (H - T - B); };
    chart.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
    var names = [['action', '#a16207'], ['minor', '#c2410c'], ['moderate', '#b91c1c'], ['major', '#7f1d1d']];
    names.forEach(function (n) {
      var v = P.thresholds_mllw_ft[n[0]];
      if (v > top) return;
      chart.appendChild(el('line', { x1: L, x2: W - R, y1: y(v), y2: y(v), stroke: n[1], 'stroke-dasharray': '4 3', 'stroke-width': 1 }, undefined, true));
      chart.appendChild(el('text', { x: L - 4, y: y(v) + 3, 'text-anchor': 'end', 'font-size': 9, fill: n[1] }, v.toFixed(1), true));
    });
    chart.appendChild(el('text', { x: L - 4, y: y(0) + 3, 'text-anchor': 'end', 'font-size': 9, fill: '#475569' }, '0', true));
    chart.appendChild(el('line', { x1: L, x2: W - R, y1: y(0), y2: y(0), stroke: '#94a3b8', 'stroke-width': 1 }, undefined, true));
    chart.appendChild(poly(hours.map(function (h) { return [x(new Date(h.time_utc).getTime()).toFixed(1), y(h.stage_mllw_ft).toFixed(1)]; }),
      { stroke: '#1d5f94', 'stroke-width': 2 }));
    if (obs.available && !obsStale) {
      var ot = new Date(obs.time_utc).getTime();
      if (ot >= t0 && ot <= t1) chart.appendChild(el('circle', { cx: x(ot), cy: y(obs.stage_mllw_ft), r: 3.5, fill: '#0f172a' }, undefined, true));
    }
    [0, Math.floor(hours.length / 2), hours.length - 1].forEach(function (i) {
      chart.appendChild(el('text', { x: x(new Date(hours[i].time_utc).getTime()), y: H - 8, 'text-anchor': i === 0 ? 'start' : i === hours.length - 1 ? 'end' : 'middle', 'font-size': 9, fill: '#475569' },
        new Date(hours[i].time_utc).toLocaleString('en-US', { timeZone: 'America/New_York', weekday: 'short', hour: 'numeric' }), true));
    });
    var ftbody = document.querySelector('#pilot-hours tbody');
    hours.forEach(function (h) {
      var tr = el('tr');
      tr.appendChild(el('td', {}, when(h.time_utc)));
      tr.appendChild(el('td', {}, h.stage_mllw_ft.toFixed(1) + ' ft'));
      tr.appendChild(el('td', {}, String(h.roads_reached)));
      tr.appendChild(el('td', {}, h.roads_reached ? range(h.deepest_estimate_in) : ''));
      ftbody.appendChild(tr);
    });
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
