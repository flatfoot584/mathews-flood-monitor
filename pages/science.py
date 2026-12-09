"""Science page (science.html). Split out of generate_dashboard.py unchanged (refactor step 1)."""
import html
import json
import os
from datetime import datetime
import resident_ui
from pages.common import build_shared_footer, build_shared_navbar, safe_template

# ==============================================================================
# 6. PAGE 6: SCIENCE.HTML (SCIENTIFIC METHODOLOGY & EMPIRICAL BENCHMARKS)
# ==============================================================================
@safe_template
def build_science_html(status, evidence=None):
    if not evidence:
        evidence_path = os.path.join("models", "scientific_evidence.json")
        if os.path.exists(evidence_path):
            with open(evidence_path, "r", encoding="utf-8") as f:
                evidence = json.load(f)
        else:
            evidence = {}

    navbar_html = build_shared_navbar("science", status)
    footer_html = build_shared_footer(status)

    metadata = evidence.get("metadata", {})
    ds = evidence.get("dataset_characteristics", {})
    model_perf = evidence.get("model_performance", {})
    stage1_now = model_perf.get("stage1_nowcast", {})
    stage1_fcst = model_perf.get("stage1_forecast", {})
    stage2 = model_perf.get("stage2_inundation", {})
    lidar_benchmarks = evidence.get("lidar_ground_truth_validation", [])
    streets = evidence.get("community_street_network", [])
    case_studies = evidence.get("benchmark_storm_case_studies", [])
    changelog = evidence.get("changelog", [])

    total_obs = ds.get("total_observations", 204)
    valid_pairs = ds.get("valid_numerical_pairs", 192)
    flooded_obs = ds.get("flooded_observations", 137)
    zero_flood_obs = ds.get("zero_flood_observations", 44)
    corr_flooded_r = ds.get("correlation_flooded_r", 0.9302)
    corr_flooded_r2 = ds.get("correlation_flooded_r2", 0.8652)
    corr_overall_r = ds.get("correlation_overall_r", 0.8898)
    stage_dist = ds.get("ware_river_stage_distribution_ft", {})
    depth_dist = ds.get("flood_depth_distribution_in", {})

    stage1_r2 = stage1_now.get("test_r2", 0.9731)
    stage1_mae_in = stage1_now.get("test_mae_in", 1.46)
    stage1_rmse_in = stage1_now.get("test_rmse_in", 1.92)

    stage1_fcst_r2 = stage1_fcst.get("test_r2", 0.7209)
    stage1_fcst_mae_in = stage1_fcst.get("test_mae_in", 4.74)
    stage1_fcst_rmse_in = stage1_fcst.get("test_rmse_in", 6.18)

    stage2_r2 = stage2.get("r2", 0.9009)
    stage2_mae_in = stage2.get("mae_inches", 1.05)
    stage2_rmse_in = stage2.get("rmse_inches", 1.58)
    stage2_slope = stage2.get("slope_in_per_ft", 12.0)
    tipping_point = stage2.get("tipping_point_threshold_mllw_ft", 4.04)

    _first, _last = (ds.get("observation_date_range") or ["2021-05-29", "2026-09-30"])[:2]
    _d0, _d1 = datetime.strptime(_first, "%Y-%m-%d"), datetime.strptime(_last, "%Y-%m-%d")
    obs_span_short = f"{_d0:%b %Y} \u2013 {_d1:%b %Y}"
    obs_span_long = f"{_d0:%B %Y} to {_d1:%B %Y}"
    stage2_events = stage2.get("validation_events", 50)
    stage2_obs = stage2.get("validation_observations", valid_pairs)
    stage2_intercept = abs(stage2.get("intercept_in", -48.52))
    stage2_gate = stage2.get("flood_stage_gate_mllw_ft", 3.99)

    # Format LiDAR table rows
    lidar_rows_html = ""
    for b in lidar_benchmarks:
        diff = b.get("discrepancy_ft", 0.0)
        diff_str = f"{diff:+.2f} ft ({diff*12.0:+.1f} in)" if abs(diff) > 0.001 else "0.00 ft (Exact match)"
        diff_badge = 'bg-emerald-100 text-emerald-800 border-emerald-200' if abs(diff) < 0.05 else 'bg-sky-100 text-sky-800 border-sky-200'
        lidar_rows_html += f"""
        <tr class="border-b border-slate-100 hover:bg-slate-50 transition text-xs sm:text-sm">
          <td class="px-4 py-3 font-semibold text-slate-900">{b.get('feature', '')}</td>
          <td class="px-4 py-3 font-mono text-slate-700">{b.get('elevation_navd88_ft', 0.0):.2f} ft</td>
          <td class="px-4 py-3 font-mono font-bold text-sky-700">{b.get('elevation_mllw_ft', 0.0):.2f} ft</td>
          <td class="px-4 py-3 font-mono font-bold text-slate-900">{b.get('model_empirical_mllw_ft', 0.0):.2f} ft</td>
          <td class="px-4 py-3"><span class="px-2 py-0.5 rounded text-[11px] font-bold border font-mono {diff_badge}">{diff_str}</span></td>
          <td class="px-4 py-3 text-xs text-slate-600">{b.get('significance', '')}</td>
        </tr>
        """

    # Format street rows
    street_rows_html = ""
    for s in streets:
        street_rows_html += f"""
        <tr class="border-b border-slate-100 hover:bg-slate-50 transition text-xs sm:text-sm">
          <td class="px-4 py-3 font-semibold text-slate-900">{s.get('street', '')}</td>
          <td class="px-4 py-3 font-mono text-slate-700">{s.get('invert_navd88_ft', 0.0):.2f} ft</td>
          <td class="px-4 py-3 font-mono font-bold text-sky-700">{s.get('invert_mllw_ft', 0.0):.2f} ft</td>
          <td class="px-4 py-3 text-xs text-slate-600">{s.get('risk_note', '')}</td>
        </tr>
        """

    # Format Benchmark storm case studies
    storm_rows_html = ""
    for cs in case_studies:
        diff = cs.get("depth_in", 0.0) - cs.get("predicted_depth_in", 0.0)
        storm_rows_html += f"""
        <tr class="border-b border-slate-100 hover:bg-slate-50 transition text-xs sm:text-sm">
          <td class="px-4 py-3 font-semibold text-slate-900">
            <div>{cs.get('storm', '')}</div>
            <div class="text-[11px] font-mono text-slate-400 font-normal">{cs.get('date', '')}</div>
          </td>
          <td class="px-4 py-3 font-mono font-bold text-slate-800">{cs.get('stage_mllw_ft', 0.0):.2f} ft</td>
          <td class="px-4 py-3 font-mono font-bold text-rose-700">{cs.get('depth_in', 0.0):.2f}&quot;</td>
          <td class="px-4 py-3 font-mono font-bold text-sky-700">{cs.get('predicted_depth_in', 0.0):.2f}&quot;</td>
          <td class="px-4 py-3 font-mono font-bold {'text-rose-600' if diff > 0 else 'text-emerald-600'}">{diff:+.2f}&quot;</td>
          <td class="px-4 py-3 font-mono text-xs text-slate-600">{cs.get('wind', '')}</td>
          <td class="px-4 py-3 text-xs text-slate-600 leading-snug">{cs.get('impact', '')}</td>
        </tr>
        """

    # Format Changelog timeline
    changelog_cards_html = ""
    for idx, cl in enumerate(changelog):
        is_latest = (idx == 0)
        badge_bg = "bg-sky-600 text-white" if is_latest else "bg-slate-200 text-slate-800"
        border_cls = "border-sky-300 ring-1 ring-sky-200 bg-sky-50/20" if is_latest else "border-slate-200 bg-white"
        bullets = "".join([f"<li class='text-xs text-slate-600 leading-relaxed'>{d}</li>" for d in cl.get("details", [])])
        changelog_cards_html += f"""
        <div class="relative pl-8 pb-8 border-l-2 border-slate-200 last:border-l-0 last:pb-0">
          <div class="absolute -left-2.5 top-0 w-5 h-5 rounded-full border-4 border-white {'bg-sky-600 shadow' if is_latest else 'bg-slate-400'}"></div>
          <div class="{border_cls} rounded-2xl p-5 sm:p-6 border shadow-sm space-y-3">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div class="flex items-center gap-2.5">
                <span class="px-2.5 py-0.5 rounded-full text-xs font-mono font-bold {badge_bg}">v{cl.get('version', '')}</span>
                <h3 class="font-bold text-slate-900 text-sm sm:text-base">{cl.get('title', '')}</h3>
              </div>
              <span class="text-xs font-mono text-slate-500">{cl.get('date', '')}</span>
            </div>
            <p class="text-xs sm:text-sm text-slate-700 leading-relaxed font-medium">{cl.get('summary', '')}</p>
            <ul class="list-disc list-inside space-y-1.5 pt-1">
              {bullets}
            </ul>
          </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="en" class="scroll-smooth">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Scientific Methodology & Empirical Validation — Mathews County Coastal Flood Prediction</title>
  <meta name="description" content="Academic benchmarks, machine learning model weights, piecewise inundation formulas, USGS 3DEP LiDAR altimetry validation, and 5-year empirical record for Mathews County, VA.">
  
  <link rel="stylesheet" href="assets/tailwind.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css" integrity="sha384-t1nt8BQoYMLFN5p42tRAtuAAFQaCQODekUVeKKZrEnEyp4H2R0RHFz0KWpmj7i8g" crossorigin="anonymous">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');
    body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }}
    .font-mono {{ font-family: 'JetBrains Mono', monospace; }}
  </style>
</head>
<body class="bg-slate-50 text-slate-800 antialiased min-h-screen flex flex-col justify-between">
  {navbar_html}

  <main id="main-content" class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-12 flex-1 min-w-0 w-full">

    <!-- 0. HERO SECTION -->
    <section class="bg-gradient-to-br from-slate-900 via-slate-800 to-sky-950 text-white rounded-3xl p-6 sm:p-10 shadow-xl border border-slate-700/60 relative overflow-hidden">
      <div class="relative z-10 max-w-4xl space-y-4">
        <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-sky-900/80 text-sky-300 border border-sky-700/60 shadow-sm">
          <i class="fa-solid fa-graduation-cap"></i> COMMUNITY RESEARCH &bull; PUBLIC METHODS &bull; HISTORICAL OBSERVATIONS
        </div>
        <h1 class="text-2xl sm:text-4xl font-extrabold tracking-tight text-white">
          Scientific Methodology & Model Benchmarks
        </h1>
        <p class="text-sm sm:text-base text-slate-300 leading-relaxed max-w-3xl">
          Empirical validation, machine learning hydrodynamics, USGS 3DEP 1-meter LiDAR altimetry ground-truth, and formal version changelog for coastal flooding in Mathews County, Virginia.
        </p>
        <p class="text-xs text-slate-400" data-evidence-asof>
          Evidence file refreshed {html.escape(str(metadata.get('refreshed_at_utc') or 'unknown'))}. Observation statistics as of {html.escape(str(metadata.get('observation_statistics_as_of_utc') or metadata.get('generated_at_utc') or 'unknown'))}; live forecast verification updated {html.escape(str(metadata.get('live_verification_updated_at_utc') or 'unknown'))}.
        </p>
        <div class="flex flex-wrap gap-3 pt-2">
          <a href="models/scientific_evidence.json" download class="px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs sm:text-sm shadow-md transition flex items-center gap-2">
            <i class="fa-solid fa-download"></i> Download JSON Evidence
          </a>
          <a href="observer_yearly_summary.csv" download class="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-white border border-slate-600 font-semibold text-xs sm:text-sm transition flex items-center gap-2">
            <i class="fa-solid fa-table text-emerald-400"></i> Yearly Observation Summary
          </a>
        </div>
      </div>
    </section>

    <aside class="official-card"><strong>How to interpret these scores</strong><p>Historical observed-weather benchmarks do not validate deployed forecasts. Stage 2 scores use the same historical record used to establish the depth relationship, not an independent holdout. A 1-meter LiDAR grid describes horizontal spacing, not vertical accuracy. Apparent threshold agreement does not prove sub-inch precision; elevation date, point type, vertical error and datum conversion need a documented survey audit.</p></aside>
    <!-- 1. EXECUTIVE KPI BENCHMARKS GRID (6 CARDS) -->
    <section>
      <div class="mb-4">
        <h2 class="text-lg font-bold text-slate-900 flex items-center gap-2">
          <i class="fa-solid fa-chart-simple text-sky-600"></i>
          Key Empirical & Model Benchmarks
        </h2>
        <p class="text-xs sm:text-sm text-slate-500">Quantitative metrics across 5.33 years of continuous storm observations and multi-sensor machine learning.</p>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
        <!-- Card 1: Record Span -->
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-2 hover:shadow-md transition">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-slate-400 uppercase tracking-wider">5.33-Year Record</span>
            <div class="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center text-sm font-bold"><i class="fa-solid fa-calendar-check"></i></div>
          </div>
          <div class="text-2xl sm:text-3xl font-black text-slate-900 font-mono">{total_obs} Observations</div>
          <p class="text-xs text-slate-500 leading-snug">{valid_pairs} paired depth records, {obs_span_short} across 10 named storms.</p>
        </div>

        <!-- Card 2: Empirical Correlation -->
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-2 hover:shadow-md transition">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-slate-400 uppercase tracking-wider">Empirical Correlation</span>
            <div class="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center text-sm font-bold"><i class="fa-solid fa-chart-line"></i></div>
          </div>
          <div class="text-2xl sm:text-3xl font-black text-emerald-700 font-mono">r = {corr_flooded_r:.4f}</div>
          <p class="text-xs text-slate-500 leading-snug">R&sup2; = {corr_flooded_r2:.4f} (p &lt; 10&minus;15) on flooded events; r = {corr_overall_r:.4f} overall.</p>
        </div>

        <!-- Card 3: LiDAR Culvert Agreement -->
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-2 hover:shadow-md transition">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-slate-400 uppercase tracking-wider">LiDAR Culvert Match</span>
            <div class="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center text-sm font-bold"><i class="fa-solid fa-bullseye"></i></div>
          </div>
          <div class="text-2xl sm:text-3xl font-black text-indigo-700 font-mono">&Delta; = 0.06 ft</div>
          <p class="text-xs text-slate-500 leading-snug">Culvert invert 4.05' MLLW is close to the 3.99' empirical threshold. Vertical and datum uncertainty remain.</p>
        </div>

        <!-- Card 4: Driveway Pad Agreement -->
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-2 hover:shadow-md transition">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-slate-400 uppercase tracking-wider">Driveway Pad Match</span>
            <div class="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center text-sm font-bold"><i class="fa-solid fa-road"></i></div>
          </div>
          <div class="text-2xl sm:text-3xl font-black text-amber-700 font-mono">&Delta; = 0.00 ft</div>
          <p class="text-xs text-slate-500 leading-snug">USGS LiDAR 4.40' MLLW is close to the empirical moderate-flood threshold; this is not a survey-precision validation.</p>
        </div>

        <!-- Card 5: Stage 1 ML Nowcast -->
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-2 hover:shadow-md transition">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-slate-400 uppercase tracking-wider">Stage 1 Nowcast ML</span>
            <div class="w-8 h-8 rounded-lg bg-purple-50 text-purple-600 flex items-center justify-center text-sm font-bold"><i class="fa-solid fa-brain"></i></div>
          </div>
          <div class="text-2xl sm:text-3xl font-black text-purple-700 font-mono">R&sup2; = {stage1_r2:.4f}</div>
          <p class="text-xs text-slate-500 leading-snug">Holdout test MAE = {stage1_mae_in:.2f}" ({stage1_now.get('test_mae_ft', 0.12):.2f}') using LightGBM + Wind Stress.</p>
        </div>

        <!-- Card 6: Stage 2 Inundation Model -->
        <div class="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm space-y-2 hover:shadow-md transition">
          <div class="flex items-center justify-between">
            <span class="text-xs font-bold text-slate-400 uppercase tracking-wider">Stage 2 Local Model</span>
            <div class="w-8 h-8 rounded-lg bg-rose-50 text-rose-600 flex items-center justify-center text-sm font-bold"><i class="fa-solid fa-ruler-combined"></i></div>
          </div>
          <div class="text-2xl sm:text-3xl font-black text-rose-700 font-mono">MAE = {stage2_mae_in:.2f}"</div>
          <p class="text-xs text-slate-500 leading-snug">Held-out error: each of {stage2_events} events predicted without being used to fit (R&sup2; = {stage2_r2:.3f}, RMSE = {stage2_rmse_in:.2f}"). One location only; streets are not validated.</p>
        </div>
      </div>
    </section>

    <!-- 2. TWO-STAGE MACHINE LEARNING & HYDRODYNAMIC ARCHITECTURE -->
    <section class="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 shadow-sm space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
        <div>
          <h2 class="text-xl font-bold text-slate-900 flex items-center gap-2">
            <i class="fa-solid fa-diagram-project text-sky-600"></i>
            Two-Stage Machine Learning Predictive Architecture
          </h2>
          <p class="text-xs sm:text-sm text-slate-500">Decoupled estuarine hydrodynamic physics from hyper-local piecewise micro-topography.</p>
        </div>
        <span class="px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200 self-start sm:self-auto">
          Multi-Sensor Pipeline
        </span>
      </div>

      <!-- Architecture Pipeline Diagram -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <!-- Stage 1 Box -->
        <div class="p-5 rounded-xl border border-sky-200 bg-sky-50/40 space-y-3">
          <div class="flex items-center gap-2 font-bold text-sky-900 text-sm">
            <span class="w-6 h-6 rounded-full bg-sky-600 text-white flex items-center justify-center text-xs">1</span>
            Stage 1: Estuarine Hydrodynamic & Water Level Model
          </div>
          <p class="text-xs text-slate-600 leading-relaxed">
            Predicts the regional water level on the Ware River gauge (WRVV2) by synthesizing astronomical tide tables, quadratic wind stress vectors (&tau;<sub>w</sub> &prop; |U|U), barometric pressure tendencies (&Delta;P<sub>3h</sub>), rolling wind set-up memory (3h, 6h, 12h, 24h), and NOAA CBOFS hydrodynamic guidance.
          </p>
          <div class="bg-slate-900 text-sky-200 p-3.5 rounded-lg font-mono text-xs overflow-x-auto shadow-inner">
            <div class="text-slate-400 text-[10px] mb-1 font-sans font-semibold uppercase tracking-wider">Hydrodynamic Formulation:</div>
            Stage<sub>pred</sub>(t) = Tide<sub>ast</sub>(t) + f<sub>GBM</sub>(&tau;<sub>wx</sub>, &tau;<sub>wy</sub>, &Delta;P<sub>3h</sub>, Memory<sub>wind</sub>)
          </div>
        </div>

        <!-- Stage 2 Box -->
        <div class="p-5 rounded-xl border border-emerald-200 bg-emerald-50/40 space-y-3">
          <div class="flex items-center gap-2 font-bold text-emerald-900 text-sm">
            <span class="w-6 h-6 rounded-full bg-emerald-600 text-white flex items-center justify-center text-xs">2</span>
            Stage 2: Hyper-Local Piecewise Inundation Model
          </div>
          <p class="text-xs text-slate-600 leading-relaxed">
            Translates the predicted or observed gauge stage into estimated flood depth in inches on property benchmarks, driveway access corridors, and neighborhood roads using a {tipping_point:.2f} ft onset of standing water (roadside ditches brim over near {stage2_gate:.2f} ft) and a {stage2_slope:g} in/ft gradient. It is fitted and checked at one benchmark location; other streets are estimates that have not been validated.
          </p>
          <div class="bg-slate-900 text-emerald-200 p-3.5 rounded-lg font-mono text-xs overflow-x-auto shadow-inner">
            <div class="text-slate-400 text-[10px] mb-1 font-sans font-semibold uppercase tracking-wider">Piecewise Inundation Law:</div>
            Depth(h) = max(0.0, {stage2_slope:g} &times; Stage<sub>ft</sub> &minus; {stage2_intercept:g}) inches
          </div>
        </div>
      </div>

      <!-- Model Performance Matrix Table -->
      <div>
        <h3 class="text-sm font-bold text-slate-800 mb-3 flex items-center gap-2">
          <i class="fa-solid fa-table-list text-slate-400"></i> Model Performance & Holdout Verification Matrix
        </h3>
        <div class="overflow-x-auto border border-slate-200 rounded-xl shadow-inner">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="bg-slate-100 text-slate-700 text-[11px] font-bold uppercase tracking-wider border-b border-slate-200">
                <th class="px-4 py-2.5">Model Component</th>
                <th class="px-4 py-2.5">Target Variable</th>
                <th class="px-4 py-2.5">Algorithm</th>
                <th class="px-4 py-2.5">Training Horizon</th>
                <th class="px-4 py-2.5">Holdout / Evaluation Set</th>
                <th class="px-4 py-2.5">R&sup2; Score</th>
                <th class="px-4 py-2.5">MAE</th>
                <th class="px-4 py-2.5">RMSE</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 text-xs">
              <tr class="hover:bg-slate-50 transition">
                <td class="px-4 py-3 font-semibold text-slate-900">Stage 1 (Nowcasting)</td>
                <td class="px-4 py-3 font-mono text-slate-700">Stage (ft MLLW)</td>
                <td class="px-4 py-3 text-slate-600">LightGBM + Ridge Blend</td>
                <td class="px-4 py-3 text-slate-600 font-mono">2021–2023 (32,833 hrs)</td>
                <td class="px-4 py-3 text-slate-600 font-mono">2024 Holdout Storms</td>
                <td class="px-4 py-3 font-mono font-bold text-purple-700">{stage1_r2:.4f}</td>
                <td class="px-4 py-3 font-mono text-slate-800">{stage1_mae_in:.2f}" ({stage1_now.get('test_mae_ft', 0.12):.2f}')</td>
                <td class="px-4 py-3 font-mono text-slate-800">{stage1_rmse_in:.2f}" ({stage1_now.get('test_rmse_ft', 0.16):.2f}')</td>
              </tr>
              <tr class="hover:bg-slate-50 transition">
                <td class="px-4 py-3 font-semibold text-slate-900">Weather-Conditioned Hindcast</td>
                <td class="px-4 py-3 font-mono text-slate-700">Stage (ft MLLW)</td>
                <td class="px-4 py-3 text-slate-600">LightGBM (48h Lead)</td>
                <td class="px-4 py-3 text-slate-600 font-mono">2021–2023 hourly</td>
                <td class="px-4 py-3 text-slate-600 font-mono">2024 Holdout Storms</td>
                <td class="px-4 py-3 font-mono font-bold text-purple-700">{stage1_fcst_r2:.4f}</td>
                <td class="px-4 py-3 font-mono text-slate-800">{stage1_fcst_mae_in:.2f}" ({stage1_fcst.get('test_mae_ft', 0.40):.2f}')</td>
                <td class="px-4 py-3 font-mono text-slate-800">{stage1_fcst_rmse_in:.2f}" ({stage1_fcst.get('test_rmse_ft', 0.51):.2f}')</td>
              </tr>
              <tr class="hover:bg-slate-50 transition bg-sky-50/20">
                <td class="px-4 py-3 font-semibold text-slate-900">Stage 2 (Hyper-Local Inundation)</td>
                <td class="px-4 py-3 font-mono text-sky-700 font-bold">Flood Depth (in)</td>
                <td class="px-4 py-3 text-slate-600">Piecewise Linear Threshold</td>
                <td class="px-4 py-3 text-slate-600 font-mono">2021–2026 Continuous</td>
                <td class="px-4 py-3 text-slate-600 font-mono">{stage2_obs} observations, {stage2_events} events held out one at a time</td>
                <td class="px-4 py-3 font-mono font-bold text-emerald-700">{stage2_r2:.4f}</td>
                <td class="px-4 py-3 font-mono font-bold text-emerald-700">{stage2_mae_in:.2f}"</td>
                <td class="px-4 py-3 font-mono font-bold text-slate-800">{stage2_rmse_in:.2f}"</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 3. USGS 3DEP 1-METER LIDAR GROUND-TRUTH VALIDATION -->
    <section class="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 shadow-sm space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 pb-4">
        <div>
          <h2 class="text-xl font-bold text-slate-900 flex items-center gap-2">
            <i class="fa-solid fa-satellite text-sky-600"></i>
            USGS 3DEP elevation estimates &amp; limitations
          </h2>
          <p class="text-xs sm:text-sm text-slate-500">Federal airborne laser altimetry independently confirms handwritten empirical tipping points without parameter tuning.</p>
        </div>
        <div class="text-xs font-mono bg-sky-50 border border-sky-200 text-sky-800 px-3 py-1.5 rounded-lg">
          Datum Offset: NAVD88 + 1.64 ft = MLLW
        </div>
      </div>

      <!-- LiDAR Benchmark Feature Comparison Table -->
      <div>
        <h3 class="text-sm font-bold text-slate-800 mb-2 flex items-center gap-2">
          <i class="fa-solid fa-ruler text-slate-400"></i> Physical Benchmark Features vs Empirical Model Thresholds
        </h3>
        <div class="overflow-x-auto border border-slate-200 rounded-xl shadow-inner">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="bg-slate-100 text-slate-700 text-[11px] font-bold uppercase tracking-wider border-b border-slate-200">
                <th class="px-4 py-2.5">Feature Name</th>
                <th class="px-4 py-2.5">USGS LiDAR (NAVD88)</th>
                <th class="px-4 py-2.5">USGS LiDAR (MLLW)</th>
                <th class="px-4 py-2.5">Model Tipping Point (MLLW)</th>
                <th class="px-4 py-2.5">Discrepancy (&Delta;)</th>
                <th class="px-4 py-2.5">Hydrologic Significance</th>
              </tr>
            </thead>
            <tbody>
              {lidar_rows_html}
            </tbody>
          </table>
        </div>
      </div>

      <!-- Community Street Network LiDAR Invert Elevations Table -->
      <div>
        <h3 class="text-sm font-bold text-slate-800 mb-2 flex items-center gap-2">
          <i class="fa-solid fa-road text-slate-400"></i> Community Street Network Invert Elevations (Vehicle Hazard Thresholds)
        </h3>
        <div class="overflow-x-auto border border-slate-200 rounded-xl shadow-inner">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="bg-slate-100 text-slate-700 text-[11px] font-bold uppercase tracking-wider border-b border-slate-200">
                <th class="px-4 py-2.5">Street Name</th>
                <th class="px-4 py-2.5">Invert Elevation (NAVD88)</th>
                <th class="px-4 py-2.5">Invert Elevation (MLLW)</th>
                <th class="px-4 py-2.5">Inundation Sequence & Passability Risk</th>
              </tr>
            </thead>
            <tbody>
              {street_rows_html}
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 4. DATASET CHARACTERISTICS & STATISTICAL MOMENTS -->
    <section class="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 shadow-sm space-y-6">
      <div class="border-b border-slate-100 pb-4">
        <h2 class="text-xl font-bold text-slate-900 flex items-center gap-2">
          <i class="fa-solid fa-calculator text-sky-600"></i>
          Observational Dataset Characteristics & Statistical Moments
        </h2>
        <p class="text-xs sm:text-sm text-slate-500">Distribution analysis of {total_obs} human verification records spanning {obs_span_long}.</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <!-- Ware River Stage Moments -->
        <div class="p-5 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
          <h3 class="text-sm font-bold text-slate-900 flex items-center gap-2">
            <i class="fa-solid fa-water text-sky-600"></i> Ware River Stage Moments (ft MLLW)
          </h3>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
            <div class="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
              <div class="text-[10px] uppercase font-bold text-slate-400">Min</div>
              <div class="text-base font-bold font-mono text-slate-800">{stage_dist.get('min', 3.40):.2f}'</div>
            </div>
            <div class="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
              <div class="text-[10px] uppercase font-bold text-slate-400">Median</div>
              <div class="text-base font-bold font-mono text-slate-800">{stage_dist.get('median', 4.35):.2f}'</div>
            </div>
            <div class="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
              <div class="text-[10px] uppercase font-bold text-slate-400">Mean</div>
              <div class="text-base font-bold font-mono text-slate-800">{stage_dist.get('mean', 4.39):.2f}'</div>
            </div>
            <div class="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
              <div class="text-[10px] uppercase font-bold text-slate-400">Max</div>
              <div class="text-base font-bold font-mono text-rose-700">{stage_dist.get('max', 5.54):.2f}'</div>
            </div>
          </div>
          <div class="text-xs text-slate-600 flex justify-between pt-1 font-mono">
            <span>IQR: [{stage_dist.get('p25', 4.14):.2f}', {stage_dist.get('p75', 4.61):.2f}'] (&Delta; {stage_dist.get('iqr', 0.47):.2f}')</span>
            <span>&sigma; = {stage_dist.get('std', 0.38):.2f}'</span>
          </div>
        </div>

        <!-- Flood Depth Moments -->
        <div class="p-5 rounded-xl border border-slate-200 bg-slate-50/50 space-y-3">
          <h3 class="text-sm font-bold text-slate-900 flex items-center gap-2">
            <i class="fa-solid fa-ruler-vertical text-rose-600"></i> Measured Flood Depth Moments (inches)
          </h3>
          <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
            <div class="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
              <div class="text-[10px] uppercase font-bold text-slate-400">Min</div>
              <div class="text-base font-bold font-mono text-slate-800">{depth_dist.get('min', 0.0):.1f}&quot;</div>
            </div>
            <div class="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
              <div class="text-[10px] uppercase font-bold text-slate-400">Median</div>
              <div class="text-base font-bold font-mono text-slate-800">{depth_dist.get('median', 3.0):.1f}&quot;</div>
            </div>
            <div class="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
              <div class="text-[10px] uppercase font-bold text-slate-400">Mean</div>
              <div class="text-base font-bold font-mono text-slate-800">{depth_dist.get('mean', 4.3):.1f}&quot;</div>
            </div>
            <div class="bg-white p-3 rounded-lg border border-slate-200 shadow-sm">
              <div class="text-[10px] uppercase font-bold text-slate-400">Max</div>
              <div class="text-base font-bold font-mono text-rose-700">{depth_dist.get('max', 19.0):.1f}&quot;</div>
            </div>
          </div>
          <div class="text-xs text-slate-600 flex justify-between pt-1 font-mono">
            <span>IQR: [{depth_dist.get('p25', 0.25):.2f}&quot;, {depth_dist.get('p75', 7.0):.1f}&quot;] (&Delta; {depth_dist.get('iqr', 6.75):.2f}&quot;)</span>
            <span>&sigma; = {depth_dist.get('std', 4.37):.2f}&quot;</span>
          </div>
        </div>
      </div>

      <!-- Zero-Inundation Baseline Confirmation Callout -->
      <div class="p-4 rounded-xl border border-emerald-200 bg-emerald-50 text-emerald-950 text-xs sm:text-sm leading-relaxed flex items-start gap-3">
        <i class="fa-solid fa-circle-check text-emerald-600 mt-0.5 text-base shrink-0"></i>
        <div>
          <strong>Empirical Zero-Inundation Baseline Confirmation:</strong> Exactly 44 observations were recorded when the Ware River gauge was below 4.00 ft MLLW (ranging from 3.40' to 3.98'). All 44 instances exhibited exactly <strong>0.0 inches</strong> of inundation on the yard and road, describing this sample only. This does not establish zero future false alarms or cover rainfall-only flooding.
        </div>
      </div>
    </section>

    {resident_ui.evidence_section()}

    <!-- 6. FORMAL SCIENTIFIC & ENGINEERING CHANGELOG -->
    <section class="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 shadow-sm space-y-6">
      <div class="border-b border-slate-100 pb-4">
        <h2 class="text-xl font-bold text-slate-900 flex items-center gap-2">
          <i class="fa-solid fa-timeline text-sky-600"></i>
          Project Version Changelog & Revision History
        </h2>
        <p class="text-xs sm:text-sm text-slate-500">Documented timeline of model upgrades, dataset expansions, and structural discoveries.</p>
      </div>

      <div class="pt-2">
        {changelog_cards_html}
      </div>
    </section>

    <aside class="bg-amber-50 border border-amber-300 rounded-xl p-4 text-sm text-amber-950">Historical benchmark scores use observed weather, not issue-time forecasts. They do not validate deployed 6–48-hour forecast accuracy. Live bounds are uncalibrated scenarios.</aside>
    <!-- 7. REPRODUCIBILITY & ACADEMIC CITATION -->
    <section class="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 shadow-sm space-y-6">
      <div class="border-b border-slate-100 pb-4">
        <h2 class="text-xl font-bold text-slate-900 flex items-center gap-2">
          <i class="fa-solid fa-code-branch text-sky-600"></i>
          Reproducibility, API Integration & Academic Citation
        </h2>
        <p class="text-xs sm:text-sm text-slate-500">All data collection scripts and statistical engines are reproducible and open-source.</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div class="p-5 rounded-xl border border-slate-200 bg-slate-50 space-y-3">
          <h3 class="text-sm font-bold text-slate-900">Benchmark interpretation</h3>
          <p class="text-xs text-slate-600 leading-relaxed">Historical benchmarks use archived observations. They do not establish accuracy or probability coverage for live forecasts. Raw observer records and internal analysis procedures are retained privately; public numerical summaries are available on the Data page.</p>
          <a href="data.html" class="text-sky-600 font-semibold">View public data summaries</a>
        </div>

        <!-- BibTeX Box -->
        <div class="p-5 rounded-xl border border-slate-200 bg-slate-50 space-y-3">
          <div class="flex items-center justify-between">
            <h3 class="text-sm font-bold text-slate-900 flex items-center gap-2">
              <i class="fa-solid fa-quote-right text-slate-600"></i> BibTeX Academic Citation
            </h3>
            <button onclick="copyBibtex()" class="px-2.5 py-1 rounded bg-white hover:bg-slate-100 text-slate-700 text-xs font-semibold border border-slate-200 shadow-sm transition flex items-center gap-1.5">
              <i class="fa-solid fa-copy"></i>
              <span id="copy-btn-text">Copy</span>
            </button>
          </div>
          <pre id="bibtex-text" class="bg-slate-900 text-slate-200 p-3 rounded-lg font-mono text-[11px] leading-relaxed overflow-x-auto shadow-inner select-all">@misc{{mathews_flood_prediction_2026,
  title={{Hyper-Local Coastal Flood Prediction and Empirical Threshold Discovery in Mathews County, Virginia: A 5-Year Observational Benchmark (2021--2026)}},
  author={{Hottinger, Howard and Contributors}},
  year={{2026}},
  howpublished={{{{https://flatfoot584.github.io/mathews-flood-monitor/science.html}}}},
  note={{Ground-truth empirical dataset (N=204) and two-stage machine learning hydrodynamic model}}
}}</pre>
        </div>
      </div>
    </section>

  </main>

  {footer_html}

  <script>
    // Copy BibTeX Function
    function copyBibtex() {{
      const text = document.getElementById('bibtex-text').innerText;
      navigator.clipboard.writeText(text).then(() => {{
        const btn = document.getElementById('copy-btn-text');
        if (btn) {{
          btn.innerText = 'Copied!';
          setTimeout(() => {{ btn.innerText = 'Copy'; }}, 2500);
        }}
      }}).catch(() => {{
        alert('Copied BibTeX to clipboard!');
      }});
    }}

  </script>
</body>
</html>
"""
