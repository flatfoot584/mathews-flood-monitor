"""Data page (data.html). Split out of generate_dashboard.py unchanged (refactor step 1)."""
import resident_ui
from pages.common import build_shared_footer, build_shared_navbar, safe_template

# ==============================================================================
# 5. PAGE 5: DATA.HTML (STORM ARCHIVE & DOWNLOADS)
# ==============================================================================
@safe_template
def build_data_html(status, ground_truth_rows, obs_rows):
    navbar_html = build_shared_navbar("data", status)
    footer_html = build_shared_footer(status)

    # Notable storms list
    notable_storms = []

    storm_cards_html = ""
    for s in notable_storms:
        badge_text = s.get("badge", "")
        is_record = "10-Yr Record" in badge_text
        border_cls = "border-rose-300 ring-2 ring-rose-200 bg-rose-50/20" if is_record else "border-slate-200 bg-white"
        badge_bg = "bg-rose-100 text-rose-800 border-rose-200" if is_record else ("bg-amber-100 text-amber-800 border-amber-200" if ("Twin" in badge_text or "Major" in badge_text) else "bg-sky-100 text-sky-800 border-sky-200")
        badge_html = f'<span class="text-[10px] font-bold px-2 py-0.5 rounded-full border {badge_bg}">{badge_text}</span>' if badge_text else ""
        depth_val = float(s['depth'].replace('\"', ''))
        depth_color = "text-rose-600" if depth_val >= 15 else ("text-orange-600" if depth_val >= 8 else "text-sky-700")

        storm_cards_html += f"""
        <div class="{border_cls} p-5 rounded-xl border shadow-sm space-y-2 flex flex-col justify-between hover:shadow-md transition">
          <div>
            <div class="flex items-center justify-between gap-1">
              <span class="text-xs font-bold text-slate-800 uppercase tracking-wider">{s['name']}</span>
              {badge_html}
            </div>
            <div class="text-[11px] text-slate-500 font-mono mt-0.5">{s['date']}</div>
            <div class="flex items-baseline justify-between pt-2">
              <div class="text-xl font-black text-slate-900 font-mono">{s['stage']}</div>
              <div class="text-sm font-bold {depth_color} font-mono">Depth: {s['depth']}</div>
            </div>
          </div>
          <div class="text-xs text-slate-600 flex flex-col gap-1 border-t border-slate-100 pt-2 mt-2">
            <span class="font-medium text-slate-700"><i class="fa-solid fa-wind text-slate-400 mr-1"></i> {s['wind']}</span>
            <span class="text-[11px] text-slate-500 italic leading-snug">{s['notes']}</span>
          </div>
        </div>
        """

    # Only explicitly public yearly aggregates are interpolated. Raw notes/rows are ignored.
    table_rows_html = ""
    for r in sorted(ground_truth_rows, key=lambda x: x.get("year", ""), reverse=True):
        if not str(r.get("year", "")).isdigit():
            continue
        values = [r.get(k, "—") for k in ("year", "record_count", "stage_min_ft", "stage_max_ft", "depth_mean_in", "depth_max_in")]
        cells = "".join(f'<td class="px-3 py-2.5 font-mono text-slate-700">{v}</td>' for v in values)
        table_rows_html += f'<tr class="hover:bg-slate-50 border-b border-slate-100 text-xs">{cells}</tr>'

    return f"""<!DOCTYPE html>
<html lang="en" class="scroll-smooth">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Storm History & Data Archive — Mathews County Flood Monitor</title>
  <meta name="description" content="Historical storm comparisons (Helene, Ian, Idalia, Ophelia) and open data downloads for Mathews County, VA.">
  
  <link rel="stylesheet" href="assets/tailwind.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css" integrity="sha384-t1nt8BQoYMLFN5p42tRAtuAAFQaCQODekUVeKKZrEnEyp4H2R0RHFz0KWpmj7i8g" crossorigin="anonymous">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');
    body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }}
    .font-mono {{ font-family: 'JetBrains Mono', monospace; }}
  </style>
</head>
<body class="bg-slate-50 text-slate-900 min-h-screen flex flex-col antialiased">

  {navbar_html}

  <main id="main-content" class="flex-grow max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-12 min-w-0 w-full w-full">

    <!-- Hero Header -->
    <section class="space-y-3">
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-100 text-sky-800 text-xs font-bold uppercase tracking-wider">
        <i class="fa-solid fa-database"></i> Storm History & Open Data
      </div>
      <h1 class="text-3xl sm:text-4xl lg:text-5xl font-black text-slate-900 tracking-tight leading-tight">
        Historical Storm Archive & Data Center
      </h1>
      <p class="text-lg text-slate-600 leading-relaxed max-w-3xl">
        Browse yearly historical observation summaries and download the live automated gauge and forecast datasets. Individual observer records remain private.
      </p>
    </section>

    <section class="bg-white rounded-2xl p-6 border border-slate-200 space-y-3">
      <h2 class="text-xl font-bold text-slate-900">Historical observation summaries</h2>
      <p class="text-slate-600">Yearly statistics preserve the project's historical context without publishing individual observer records or notebook images. These are historical measurements, not an evaluation of today's forecast accuracy.</p>
    </section>

    <!-- 2. DATA DOWNLOAD CENTER -->
    <section class="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 shadow-sm space-y-5">
      <div>
        <h2 class="text-xl sm:text-2xl font-bold text-slate-900 flex items-center gap-2">
          <i class="fa-solid fa-file-arrow-down text-sky-600"></i>
          Download public data
        </h2>
        <p class="text-xs sm:text-sm text-slate-500 mt-1">
          These downloads contain public automated observations, forecasts, and yearly historical summaries. Original observer records and internal documents are not published.
        </p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
        <!-- Download 1 -->
        <a href="archive_hourly_observations.csv" class="p-5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-sky-50/50 hover:border-sky-300 transition group flex flex-col justify-between">
          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold text-sky-700 uppercase">Hourly Archive</span>
              <i class="fa-solid fa-download text-slate-400 group-hover:text-sky-600 transition"></i>
            </div>
            <div class="font-bold text-slate-900 text-sm">Hourly sensor observations (CSV)</div>
            <p class="text-xs text-slate-600 leading-relaxed">
              Permanent cumulative hourly dataset appended every 30 minutes in the cloud.
            </p>
          </div>
          <div class="text-[11px] text-slate-400 font-mono pt-4">Updated every 30 mins</div>
        </a>

        <!-- Download 2 -->
        <a href="observer_yearly_summary.csv" class="p-5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-sky-50/50 hover:border-sky-300 transition group flex flex-col justify-between">
          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold text-sky-700 uppercase">Ground Truth</span>
              <i class="fa-solid fa-download text-slate-400 group-hover:text-sky-600 transition"></i>
            </div>
            <div class="font-bold text-slate-900 text-sm">Yearly observation summary (CSV)</div>
            <p class="text-xs text-slate-600 leading-relaxed">
              Yearly record counts and numerical stage/depth summaries; no individual records, notebook images, or free-text notes.
            </p>
          </div>
          <div class="text-[11px] text-slate-400 font-mono pt-4">Yearly aggregates &bull; 2021–2026</div>
        </a>

        <!-- Download 3 -->
        <a href="latest_status.json" class="p-5 rounded-xl border border-slate-200 bg-slate-50 hover:bg-sky-50/50 hover:border-sky-300 transition group flex flex-col justify-between">
          <div class="space-y-2">
            <div class="flex items-center justify-between">
              <span class="text-xs font-bold text-sky-700 uppercase">JSON API</span>
              <i class="fa-solid fa-download text-slate-400 group-hover:text-sky-600 transition"></i>
            </div>
            <div class="font-bold text-slate-900 text-sm">Current conditions &amp; forecast (JSON)</div>
            <p class="text-xs text-slate-600 leading-relaxed">
              Real-time API JSON endpoint with current stage, sector elevations, passability, and 48h outlook.
            </p>
          </div>
          <div class="text-[11px] text-slate-400 font-mono pt-4">REST API &bull; Live</div>
        </a>
      </div>
    </section>

    {resident_ui.reporting()}

    <!-- 3. GROUND TRUTH OBSERVATION EXPLORER TABLE -->
    <section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden space-y-4 p-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 class="text-xl font-bold text-slate-900">Yearly Observation Summary</h2>
          <p class="text-xs sm:text-sm text-slate-500">Yearly numeric aggregates, sorted newest first. Raw observer records are retained privately.</p>
        </div>
        <div class="text-xs text-slate-500 font-mono">
          Aggregate historical records
        </div>
      </div>

      <div class="overflow-x-auto max-h-[640px] overflow-y-auto border border-slate-200 rounded-xl shadow-inner">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="sticky top-0 bg-slate-100 text-slate-700 text-[11px] font-bold uppercase tracking-wider border-b border-slate-200 z-10 shadow-sm">
              <th class="px-3 py-2.5">Year</th>
              <th class="px-3 py-2.5">Record count</th>
              <th class="px-3 py-2.5">Minimum stage (ft)</th>
              <th class="px-3 py-2.5">Maximum stage (ft)</th>
              <th class="px-3 py-2.5">Mean depth (in)</th>
              <th class="px-3 py-2.5">Maximum depth (in)</th>
            </tr>
          </thead>
          <tbody>
            {table_rows_html}
          </tbody>
        </table>
      </div>
    </section>

  </main>

  {footer_html}
</body>
</html>
"""
