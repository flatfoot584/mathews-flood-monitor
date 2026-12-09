"""Exploratory Gwynn's Island / Hudgins page (gwynns_island.html).

Terrain-screening only. The page never shows a depth, an alert tier or a "dry" statement, and says so.
All numbers come from pilot_gwynns_island.json (written by pilot_zone.py); the road geometry from
zones/gwynns-island.geometry.json. Without pilot data the page says the information is unavailable.
"""
import json
from pathlib import Path

from feedback import feedback_html
from pages.common import safe_template

PILOT_JS = (Path(__file__).resolve().parent / 'js' / 'pilot.js').read_bytes().decode('utf-8')

UNAVAILABLE = {
    'schema_version': 1, 'zone_id': 'gwynns-island', 'exploratory': True, 'calibration_status': 'screening',
    'generated_at_utc': '', 'gauge': {'id': 'WCKV2', 'name': 'Piankatank River above Wharf Creek near Hudgins, VA',
                                      'datum_offset_navd88_minus_mllw_ft': -1.10},
    'thresholds_mllw_ft': {'action': 2.5, 'minor': 3.0, 'moderate': 3.5, 'major': 4.0},
    'estimate': {'inches_per_foot': 12.0, 'plus_minus_in': 7.0},
    'roads': [], 'observation': {'available': False}, 'forecast': {'available': False}, 'source_health': {},
}


def _json_for_script(value):
    return json.dumps(value, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Gwynn's Island and Hudgins flood research (exploratory) | Mathews Flood Monitor</title>
<meta name="description" content="Exploratory, unverified research on which Gwynn's Island and Hudgins, Virginia roads a tide or storm water level could reach, with the NWS Piankatank River forecast. Not an alert. Community input welcome.">
<style>
:root{--ink:#1e293b;--mut:#475569;--line:#e2e8f0;--bg:#f8fafc}
*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;color:var(--ink);background:var(--bg)}
a{color:#0b5a8a}.skip{position:absolute;left:-999px}.skip:focus{left:8px;top:8px;background:#fff;padding:6px;z-index:9}
header.top{background:#0f172a;color:#fff;padding:10px 16px;display:flex;gap:16px;flex-wrap:wrap;align-items:baseline}
header.top a{color:#fff}header.top strong{font-size:17px}
.wrap{max-width:1080px;margin:0 auto;padding:16px}
h1{font-size:24px;margin:8px 0 2px}h2{font-size:17px;margin:0 0 8px}
.tag{font-size:12px;font-weight:700;border-radius:4px;padding:2px 8px;background:#fef3c7;border:1px solid #b45309;color:#78350f;vertical-align:middle}
.banner{border:2px solid #b45309;background:#fffbeb;border-radius:10px;padding:12px 16px;margin:14px 0}
.fresh{border:2px solid #b91c1c;background:#fef2f2;border-radius:10px;padding:8px 16px;margin:12px 0;font-weight:600}
.fresh p{margin:4px 0}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:12px 0}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px}
.big{font:700 26px/1.15 ui-monospace,Menlo,monospace}.lbl{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--mut)}
.note{color:var(--mut);font-size:14px}
.main{display:grid;grid-template-columns:1.25fr 1fr;gap:12px}
.mapbox{background:#fff;border:1px solid var(--line);border-radius:12px;padding:10px}
svg{width:100%;height:auto;display:block;border-radius:8px}
.ctl input{width:100%}
.btns button{font:inherit;font-size:13px;border:1px solid #94a3b8;background:#fff;border-radius:999px;padding:6px 12px;margin:3px 4px 3px 0;cursor:pointer;min-height:36px}
.btns button:hover{background:#f1f5f9}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px;color:var(--mut);margin-top:8px}
.sw{display:inline-block;width:12px;height:12px;border-radius:2px;vertical-align:-2px;margin-right:4px}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:6px;border-bottom:1px solid var(--line)}th{font-size:12px;text-transform:uppercase;color:var(--mut)}
.hit{color:#b91c1c;font-weight:700}.no{color:#1d5f94}
.scroll{max-height:440px;overflow:auto}
.cmp td:first-child{font-weight:600}
.limits li{margin:6px 0}
footer{max-width:1080px;margin:0 auto;padding:8px 16px 32px;color:var(--mut);font-size:14px}
@media(max-width:820px){.grid,.main{grid-template-columns:1fr}}
</style>
</head>
<body>
<a class="skip" href="#main-content">Skip to content</a>
<header class="top"><strong>Mathews Flood Monitor</strong><a href="index.html">Blackwater dashboard</a><a href="alerts.html">Alerts</a><a href="guide.html">Guide</a><a href="gwynns_island.html" aria-current="page"><u>Exploring: Gwynn's Island</u> <span class="tag">experimental</span></a><a href="about.html">About</a><a href="science.html">Methods &amp; evidence</a><a href="#feedback">Send input</a></header>
<main id="main-content" class="wrap">
<h1>Gwynn's Island and Hudgins <span class="tag">EXPLORATORY</span></h1>
<p class="note">Research toward covering more of Mathews County. Separate from the Blackwater monitor, which is the only area with checked depth estimates.</p>
<div class="banner"><strong>Not verified. Not an alert. Rough estimates only.</strong> This page works out, from ground elevation alone, which roads a water level <em>could reach</em> and roughly how high that level would stand above each road's lowest dip. It has never been checked against flooding here. The estimates are typically off by 7 inches or more, and can be off by much more because water levels differ from place to place. They describe the lowest dip only, so the rest of a road may be shallower or dry. A road that is not marked is <strong>not</strong> confirmed dry, and a marked road is not confirmed flooded. <strong>Never drive through floodwater, and do not use this page to decide whether it is safe.</strong> Follow the National Weather Service and Mathews County Emergency Management. This is a community research project with no warranty.</div>
<div id="pilot-fresh" class="fresh" role="alert" hidden></div>

<div class="grid">
 <div class="card"><div class="lbl">Piankatank gauge (WCKV2), measured</div><div class="big" id="pilot-now">Loading…</div><div class="note" id="pilot-now-note"></div></div>
 <div class="card"><div class="lbl">NWS forecast, next 48 hours</div><div class="big" id="pilot-fc">Loading…</div><div class="note" id="pilot-fc-note"></div></div>
 <div class="card"><div class="lbl">Roads the slider level could reach</div><div class="big" id="pilot-count">-</div><div class="note" id="pilot-count-note"></div></div>
</div>

<div class="card" id="pilot-chart-wrap" style="margin-bottom:12px">
 <h2>NWS forecast for the gauge, with the official NWS stages</h2>
 <div style="position:relative;height:260px"><canvas id="pilot-chart" role="img" aria-label="Forecast water level at the Piankatank gauge for the next 48 hours, with NWS action, minor, moderate and major stages. The same numbers are in the table below."></canvas></div>
 <p class="note">Feet above MLLW. Hover or touch the line to see the time, level and rough road estimates; click or tap a point to move the map to that level. Dashed lines are the NWS stages for this gauge. The black dot is the latest measurement. This is the NWS forecast as published; we have not yet tested how accurate it is for this gauge. We are now saving every forecast so that we can.</p>
 <details><summary>Hour by hour: roads reached and the deepest rough estimate</summary>
 <div class="scroll"><table id="pilot-hours"><thead><tr><th>Time</th><th>Level</th><th>Roads</th><th>Deepest (rough)</th></tr></thead><tbody></tbody></table></div></details>
</div>

<div class="main">
 <div class="mapbox">
  <div class="ctl"><label for="pilot-level"><strong>Water level at the gauge: <span id="pilot-level-mllw"></span> ft MLLW</strong> <span class="note">(<span id="pilot-level-navd"></span> ft NAVD88)</span></label>
   <input id="pilot-level" type="range" min="0" max="7.5" step="0.05" value="1" aria-describedby="pilot-count-note">
   <div class="btns"><button type="button" data-level="now">Latest measurement</button><button type="button" data-level="peak">Forecast peak</button><button type="button" data-level="3">3.0 ft: NWS minor</button><button type="button" data-level="3.5">3.5 ft: NWS moderate</button><button type="button" data-level="4">4.0 ft: NWS major</button><button type="button" data-level="5.25">5.25 ft: Nov 26, 2026 peak</button></div></div>
  <svg id="pilot-map" role="img" aria-label="Map of Gwynn's Island and Hudgins roads, coloured by whether the chosen water level could reach them"></svg>
  <div class="legend">
   <b style="color:var(--ink)">Rough water above a road's lowest dip:</b>
   <span><span class="sw" style="background:#d97706"></span>under 6 in</span>
   <span><span class="sw" style="background:#dc2626"></span>6 to 18 in</span>
   <span><span class="sw" style="background:#7f1d1d"></span>over 18 in</span>
   <span><span class="sw" style="background:#1d5f94"></span>Assessed, not reached at this level</span>
   <span><span class="sw" style="background:#64748b"></span>Not assessed (above the 6 ft study range)</span>
  </div>
  <div class="legend"><strong style="color:var(--ink)">Ground elevation (NAVD88):</strong>
   <span><span class="sw" style="background:rgb(165,15,21)"></span>under 2 ft</span><span><span class="sw" style="background:rgb(228,100,70)"></span>2-3</span><span><span class="sw" style="background:rgb(240,150,100)"></span>3-4</span><span><span class="sw" style="background:rgb(249,200,140)"></span>4-5</span><span><span class="sw" style="background:rgb(253,233,168)"></span>5-6</span><span><span class="sw" style="background:rgb(236,236,226)"></span>over 6</span><span><span class="sw" style="background:rgb(206,226,242)"></span>water</span></div>
 </div>
 <div class="card"><h2>Roads, lowest first</h2><p class="note">"Reached at" is the gauge level where the road's lowest dip would first be reached. One low dip marks the whole road. The range is the estimate plus or minus 7 inches and describes the lowest dip only.</p>
  <div class="scroll"><table id="pilot-roads"><thead><tr><th>Road</th><th>Reached at</th><th>At the slider level</th><th>Rough water above lowest dip</th></tr></thead><tbody></tbody></table></div></div>
</div>

<div class="card" style="margin-top:12px"><h2>How this differs from the Blackwater monitor</h2>
<div class="scroll"><table class="cmp"><thead><tr><th></th><th>Blackwater</th><th>Gwynn's Island (this page)</th></tr></thead><tbody>
<tr><td>Water depth in inches</td><td>Modeled, and checked against 5 years of observations at one spot</td><td><strong>Rough geometric estimate only</strong>: gauge level minus the road's lowest dip, plus or minus 7 inches or more. Nothing here to check it against yet</td></tr>
<tr><td>Alert tiers and phone alerts</td><td>Yes</td><td><strong>No.</strong> This page sends no alerts</td></tr>
<tr><td>Forecast</td><td>NWS forecast with our own accuracy record</td><td>NWS forecast as published. Accuracy for this gauge is untested</td></tr>
<tr><td>Evidence</td><td>192 observations; held-out error about 1 inch</td><td>Ground elevation and a datum check only. No flood records yet</td></tr>
<tr><td>Status</td><td>Calibrated (one location)</td><td>Exploratory screening</td></tr>
</tbody></table></div></div>

<div class="card" style="margin-top:12px"><h2>What could be wrong</h2>
<ul class="limits">
<li><strong>What it uses:</strong> 2018-2020 lidar ground elevation (USGS), the Piankatank gauge, and a conversion between the gauge's datum and ground elevation of about 1.1 ft. NOAA's VDatum tool agrees to within 0.03 ft.</li>
<li><strong>How the estimate is made:</strong> the gauge level minus the ground elevation at each road's lowest dip, at 12 inches per foot. It is not the Blackwater model and is not calibrated. It assumes the water at the road is the same height as at the gauge, which was not true across nearby gauges on Nov 26 (about 1.6 ft apart).</li>
<li><strong>Elevation error:</strong> about 0.3 to 0.6 ft at 95% confidence, and the ground may have changed since 2018-2020. That is a 4 to 7 inch error built in, before any difference between the gauge and the road.</li>
<li><strong>No connection test:</strong> a road is marked once the level reaches its lowest dip, whether or not water can get there or stay long enough. Short or isolated dips are overstated.</li>
<li><strong>Not modeled:</strong> rain, culverts and ditches, waves, and wind effects that make the Bay and the rivers differ. During the Nov 26, 2026 flood, nearby gauges differed by about 1.6 ft.</li>
<li><strong>One gauge:</strong> everything is driven by the Piankatank gauge, about 2 km from the island. If it is wrong or offline, this page is wrong or says it is unavailable.</li>
<li><strong>Not verified:</strong> no road-level flood record from this area has been used. We are asking the county for the November 26-27 records so that we can test this. Until then, treat every mark as a question to check.</li>
</ul></div>
__FEEDBACK__
<p class="note" id="pilot-updated"></p>
</main>
<footer>Elevation: USGS 3DEP (public domain). Roads: U.S. Census TIGER. Water level: NOAA National Water Prediction Service. Independent community research by Howard Hottinger; no agency endorsement is implied. Never enter flooded roads.</footer>
<script src="assets/chart.umd.min.js"></script>
<script id="pilot-data" type="application/json">__PILOT__</script>
<script id="pilot-geo" type="application/json">__GEO__</script>
<script>
__JS__</script>
</body></html>
"""


@safe_template
def _render(_site_status, pilot, geometry):
    return (TEMPLATE.replace('__PILOT__', _json_for_script(pilot))
            .replace('__GEO__', _json_for_script(geometry)).replace('__FEEDBACK__', feedback_html()).replace('__JS__', PILOT_JS))


def build_pilot_html(pilot, geometry):
    """Render the exploratory page. `pilot` falls back to an explicit 'unavailable' state when missing."""
    return _render({}, pilot or UNAVAILABLE, geometry)
