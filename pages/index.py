"""Live monitor page (index.html / flood_dashboard.html). Split out of generate_dashboard.py unchanged (refactor step 1)."""
import json
from pathlib import Path
import resident_ui
from runtime_safety import finite_number
from zones import default_zone
from pages.common import TIER_STYLES, build_shared_footer, build_shared_navbar, display_value, safe_template

# The page script lives in pages/js/index.js so it can be linted (node --check) and read on its
# own. It is spliced back inline, byte-for-byte, so rendered pages are identical (refactor step 2).
INDEX_JS = (Path(__file__).resolve().parent / 'js' / 'index.js').read_bytes().decode('utf-8')

# ==============================================================================
# 1. PAGE 1: INDEX.HTML (LIVE MONITOR & INTERACTIVE MAP)
# ==============================================================================
@safe_template
def build_index_html(status, obs_rows, fcst_rows):
    curr = status.get("current_conditions", {})
    outl = status.get("forecast_48h_outlook", {})
    if not fcst_rows or status.get("display_only_fallback"):
        fcst_rows = status.get("forecast_hourly_timeline", [])

    stage = display_value(curr.get("ware_river_stage_mllw_ft", "N/A"))
    stage_navd = display_value(curr.get("ware_river_stage_navd88_ft", "N/A"))
    depth = display_value(curr.get("estimated_local_flood_depth_in", 0.0))
    tier = curr.get("flood_risk_tier", 0)
    tier_info = TIER_STYLES.get(tier, TIER_STYLES[-1])
    _j = resident_ui.jargon
    J_MLLW = _j('mllw', 'MLLW')
    J_NAVD88 = _j('navd88', 'NAVD88')
    passability = curr.get("vehicle_passability", "ALL VEHICLES PASSABLE")
    sectors = curr.get("site_sectors", {})
    streets = curr.get("community_streets", {})
    if not streets or not sectors:
        import micro_topography
        stg_val = float(stage) if isinstance(stage, (int, float)) else None
        st_eval = micro_topography.evaluate_compound_inundation(stg_val)
        if not streets:
            streets = st_eval.get("streets", {})
        if not sectors:
            sectors = st_eval.get("sectors", {})

    street_cards_html = ""
    for st_name, st_info in (streets or {}).items():
        st_depth = st_info.get("depth_in", 0.0)
        st_code = st_info.get("code", "GREEN")
        st_inv_mllw = st_info.get("invert_mllw_ft", 4.0)
        st_inv_navd = st_info.get("invert_navd88_ft", round(st_inv_mllw + default_zone().datum_offset_navd88_minus_mllw_ft, 2))
        
        badge_cls = "bg-emerald-50 text-emerald-800 border-emerald-200" if st_code == "GREEN" else \
                    "bg-amber-50 text-amber-800 border-amber-200" if st_code == "YELLOW" else \
                    "bg-orange-50 text-orange-800 border-orange-200" if st_code == "ORANGE" else \
                    "bg-red-50 text-red-800 border-red-200"
                    
        dot_cls = "bg-emerald-500" if st_code == "GREEN" else \
                  "bg-amber-500" if st_code == "YELLOW" else \
                  "bg-orange-500" if st_code == "ORANGE" else "bg-red-600"
                  
        street_cards_html += f"""
          <div class="p-3.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-white hover:border-slate-300 shadow-xs transition">
            <div class="flex items-center justify-between mb-1.5">
              <span class="font-bold text-xs text-slate-900">{st_name}</span>
              <span class="inline-flex items-center gap-1.5 text-[10px] font-bold px-2 py-0.5 rounded-full border {badge_cls}">
                <span class="w-1.5 h-1.5 rounded-full {dot_cls}"></span>
                {st_info.get("status", "Dry")}
              </span>
            </div>
            <div class="flex items-baseline justify-between text-xs text-slate-500 font-mono">
              <span class="text-[11px] text-slate-400">Elev: {st_inv_mllw}' MLLW</span>
              <span class="font-bold text-slate-800 font-mono">{st_depth}" Water</span>
            </div>
          </div>
        """

    ditch_depth = sectors.get('ditches', {}).get('depth_in', 0)
    ditch_depth_str = ditch_depth if ditch_depth is not None else 'Unknown'
    ditch_status = sectors.get('ditches', {}).get('status', 'DRY')
    ditch_w = min(100, max(2, int((ditch_depth or 0) * 15)))

    road_depth = sectors.get('road_apron', {}).get('depth_in', 0)
    road_depth_str = road_depth if road_depth is not None else 'Unknown'
    road_status = sectors.get('road_apron', {}).get('status', 'DRY')
    road_w = min(100, max(2, int((road_depth or 0) * 15)))

    drive_depth = sectors.get('main_driveway', {}).get('depth_in', 0)
    drive_depth_str = drive_depth if drive_depth is not None else 'Unknown'
    drive_status = sectors.get('main_driveway', {}).get('status', 'DRY')
    drive_w = min(100, max(2, int((drive_depth or 0) * 15)))

    lawn_depth = sectors.get('yard_lawn', {}).get('depth_in', 0)
    lawn_depth_str = lawn_depth if lawn_depth is not None else 'Unknown'
    lawn_status = sectors.get('yard_lawn', {}).get('status', 'DRY')
    lawn_w = min(100, max(2, int((lawn_depth or 0) * 15)))

    garage_depth = sectors.get('garage_foundation', {}).get('depth_in', 0)
    garage_depth_str = garage_depth if garage_depth is not None else 'Unknown'
    garage_status = sectors.get('garage_foundation', {}).get('status', 'SAFE')
    garage_w = min(100, max(2, int((garage_depth or 0) * 15)))

    sector_bars_html = f"""
      <div class="space-y-3 pt-1">
        <div>
          <div class="flex justify-between text-xs font-medium mb-1">
            <span class="text-slate-700 font-semibold"><i class="fa-solid fa-water text-sky-500 mr-1.5"></i> 1. Bayshore Waterfront Ditches &amp; Swales (Elev: 3.99' {J_MLLW} / 2.35' {J_NAVD88})</span>
            <span class="font-mono font-semibold {'text-sky-700 font-bold' if (ditch_depth or 0) > 0 else 'text-slate-400'}">
              {ditch_depth_str}" Water ({ditch_status})
            </span>
          </div>
          <div class="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden">
            <div class="{'bg-sky-500' if (ditch_depth or 0) > 0 else 'bg-slate-300'} h-full rounded-full transition-all" style="width: {ditch_w}%"></div>
          </div>
        </div>
        <div>
          <div class="flex justify-between text-xs font-medium mb-1">
            <span class="text-slate-700 font-semibold"><i class="fa-solid fa-road text-amber-500 mr-1.5"></i> 2. Lower Residential Blocks — Allview / Hobday / New Little St South (Elev: 4.15' {J_MLLW} / 2.51' {J_NAVD88})</span>
            <span class="font-mono font-semibold {'text-amber-700 font-bold' if (road_depth or 0) > 0 else 'text-emerald-700'}">
              {road_depth_str}" Water ({road_status})
            </span>
          </div>
          <div class="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden">
            <div class="{'bg-amber-500' if (road_depth or 0) > 0 else 'bg-emerald-500'} h-full rounded-full transition-all" style="width: {road_w}%"></div>
          </div>
        </div>
        <div>
          <div class="flex justify-between text-xs font-medium mb-1">
            <span class="text-slate-700 font-semibold"><i class="fa-solid fa-car text-orange-500 mr-1.5"></i> 3. Daniel Ave Central Spine &amp; Julian St — Primary Route (Elev: 4.40' {J_MLLW} / 2.76' {J_NAVD88})</span>
            <span class="font-mono font-semibold {'text-orange-700 font-bold' if (drive_depth or 0) > 0 else 'text-emerald-700 font-bold'}">
              {drive_depth_str}" Water ({drive_status})
            </span>
          </div>
          <div class="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden">
            <div class="{'bg-orange-500' if (drive_depth or 0) > 0 else 'bg-emerald-500'} h-full rounded-full transition-all" style="width: {drive_w}%"></div>
          </div>
        </div>
        <div>
          <div class="flex justify-between text-xs font-medium mb-1">
            <span class="text-slate-700 font-semibold"><i class="fa-solid fa-tree text-emerald-600 mr-1.5"></i> 4. Upper Residential Grounds &amp; Northern Lots (Elev: 4.60' {J_MLLW} / 2.96' {J_NAVD88})</span>
            <span class="font-mono font-semibold {'text-red-700 font-bold' if (lawn_depth or 0) > 0 else 'text-emerald-700'}">
              {lawn_depth_str}" Water ({lawn_status})
            </span>
          </div>
          <div class="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden">
            <div class="{'bg-red-500' if (lawn_depth or 0) > 0 else 'bg-emerald-500'} h-full rounded-full transition-all" style="width: {lawn_w}%"></div>
          </div>
        </div>
        <div>
          <div class="flex justify-between text-xs font-medium mb-1">
            <span class="text-slate-700 font-semibold"><i class="fa-solid fa-house text-blue-600 mr-1.5"></i> 5. Ridge High Ground Pads &amp; Northern Home Footprints (Elev: 4.90' {J_MLLW} / 3.26' {J_NAVD88})</span>
            <span class="font-mono font-semibold {'text-red-700 font-bold' if (garage_depth or 0) > 0 else 'text-emerald-700'}">
              {garage_depth_str}" Water ({garage_status})
            </span>
          </div>
          <div class="w-full bg-slate-100 h-2.5 rounded-full overflow-hidden">
            <div class="{'bg-red-600' if (garage_depth or 0) > 0 else 'bg-emerald-500'} h-full rounded-full transition-all" style="width: {garage_w}%"></div>
          </div>
        </div>
      </div>
    """

    wind_spd = display_value(curr.get("yorktown_wind_speed_mph", "N/A"))
    wind_dir = display_value(curr.get("yorktown_wind_dir_cardinal", "N/A"))
    wind_deg = display_value(curr.get("yorktown_wind_dir_deg", "N/A"))
    wind_gst = display_value(curr.get("yorktown_wind_gust_mph", "N/A"))
    along_bay = display_value(curr.get("along_bay_wind_vector_mph", "N/A"))
    baro = display_value(curr.get("yorktown_baro_pressure_mb", "N/A"))
    surge = display_value(curr.get("windmill_point_storm_surge_residual_ft", "N/A"))
    sw_surge = display_value(curr.get("sewells_point_storm_surge_residual_ft", "N/A"))
    sw_water = display_value(curr.get("sewells_point_water_level_mllw_ft", "N/A"))
    bay_grad = display_value(curr.get("bay_hydraulic_gradient_ft", "N/A"))
    bay_slope = display_value(curr.get("bay_hydraulic_slope_ft_per_mile", "N/A"))
    bay_dir = curr.get("bay_hydraulic_pressure_direction", "N/A")
    fort_info = status.get("fort_monroe", {})
    fort_elev = display_value(fort_info.get("elevation_navd88_ft", "N/A"))
    fort_mllw = display_value(fort_info.get("water_level_mllw_ft", "N/A"))
    fort_fresh = fort_info.get("fresh", False)

    peak_stage = display_value(outl.get("peak_forecast_stage_mllw_ft", "N/A"))
    peak_stage_q10 = display_value(outl.get("peak_forecast_stage_q10_ft", "N/A"))
    peak_stage_q90 = display_value(outl.get("peak_forecast_stage_q90_ft", "N/A"))
    peak_depth_q10 = display_value(outl.get("peak_estimated_flood_depth_q10_in", 0.0))
    peak_depth_q90 = display_value(outl.get("peak_estimated_flood_depth_q90_in", 0.0))
    ci_summary = outl.get("scenario_range_summary", "")
    slope_summary = outl.get("bay_hydraulic_slope_summary", "")
    peak_time = display_value(outl.get("peak_forecast_stage_time_local", "N/A"))
    peak_depth = display_value(outl.get("peak_estimated_flood_depth_in", 0.0))
    peak_tier = outl.get("peak_risk_tier", 0)
    peak_tier_info = TIER_STYLES.get(peak_tier, TIER_STYLES[-1])
    peak_passability = outl.get("peak_vehicle_passability", "ALL VEHICLES PASSABLE")
    hours_flooded = outl.get("hours_at_or_above_action_stage", 0)
    advisory_summary = outl.get("advisory_summary", "No flooding expected.")

    codes = [curr.get("vehicle_passability_code", "UNKNOWN"), outl.get("peak_vehicle_passability_code", "UNKNOWN")]
    route_unknown = "UNKNOWN" in codes or status["data_quality"]["state"] != "healthy"
    route_flooded = any(code in ("YELLOW", "ORANGE", "RED") for code in codes)
    route_dry = not route_unknown and not route_flooded and all(code == "GREEN" for code in codes)
    route_title = "DO NOT ENTER FLOODED ROADS" if route_flooded else "CONDITIONS UNKNOWN" if route_unknown else "NO MODELED STANDING WATER"
    route_description = "Check actual conditions. Never drive into standing or moving floodwater."

    # Human headline logic
    if status["data_quality"]["state"] != "healthy":
        headline = "Data Incomplete — Flood Safety Cannot Be Confirmed"
        sub_headline = "Some observations or forecasts are missing or stale. Check official forecasts and actual road conditions."
    elif tier == 0 and peak_tier == 0:
        headline = "No tidal inundation estimated"
        sub_headline = f"Ware River stage is currently {stage} ft MLLW. Water will remain safely contained in marsh ditches over the next 48 hours."
    elif tier == 0 and peak_tier == 1:
        headline = f"Nuisance Ditch Overflow Expected Around {peak_time.split(' ')[1] if ' ' in str(peak_time) else peak_time}"
        sub_headline = f"Current water level is safe ({stage} ft), but peak tide is forecast to reach {peak_stage} ft. Ditch beds will overflow into low grassy spots."
    elif peak_tier == 2:
        headline = f"Driveway Flooding Warning — Passenger Cars Blocked at High Tide"
        sub_headline = f"Water is forecast to crest at {peak_stage} ft around {peak_time}, covering the driveway with approx {peak_depth}\" of water. Sedans should move before peak tide."
    elif peak_tier == 3:
        headline = f"Severe Coastal Inundation Warning — Property Submerged"
        sub_headline = f"Extreme high tide and storm surge will crest at {peak_stage} ft around {peak_time} with {peak_depth}\"+ water across roads and yard. Do not enter flooded roads, regardless of vehicle clearance."
    else:
        headline = "Live Coastal Flood Advisory"
        sub_headline = advisory_summary

    navbar_html = build_shared_navbar("live", status)
    footer_html = build_shared_footer(status)

    J_SCEN = _j('scenario-range', 'scenario range')
    J_SCEN_CAP = _j('scenario-range', 'Scenario range')
    J_SURG = _j('surge-residual', 'Surge')
    J_GRAD = _j('hydraulic-gradient', 'Bay Hydraulic Slope')

    curr_data = status.get("current_conditions", {})
    outl_data = status.get("forecast_48h_outlook", {})

    slim_curr = {
        "ware_river_stage_mllw_ft": curr_data.get("ware_river_stage_mllw_ft"),
        "yorktown_wind_speed_mph": curr_data.get("yorktown_wind_speed_mph"),
        "yorktown_wind_dir_cardinal": curr_data.get("yorktown_wind_dir_cardinal"),
        "yorktown_baro_pressure_mb": curr_data.get("yorktown_baro_pressure_mb"),
        "windmill_point_storm_surge_residual_ft": curr_data.get("windmill_point_storm_surge_residual_ft"),
        "sewells_point_storm_surge_residual_ft": curr_data.get("sewells_point_storm_surge_residual_ft"),
        "estimated_local_flood_depth_in": curr_data.get("estimated_local_flood_depth_in"),
        "vehicle_passability": curr_data.get("vehicle_passability"),
        "community_streets": {k: {"depth_in": v.get("depth_in"), "status": v.get("status"), "code": v.get("code")}
                              for k, v in curr_data.get("community_streets", {}).items()}
    }
    slim_fort = {
        "elevation_navd88_ft": fort_info.get("elevation_navd88_ft"),
        "water_level_mllw_ft": fort_info.get("water_level_mllw_ft"),
        "fresh": fort_fresh
    }
    slim_outl = {
        "peak_forecast_stage_mllw_ft": outl_data.get("peak_forecast_stage_mllw_ft"),
        "peak_hazard_time_local": outl_data.get("peak_hazard_time_local"),
        "peak_forecast_stage_time_local": outl_data.get("peak_forecast_stage_time_local")
    }

    # Embed pruned data for charts and Leaflet (slims HTML significantly while preserving forecast tests)
    embedded_data_json = json.dumps({
        "status": {
            "current_conditions": slim_curr,
            "forecast_48h_outlook": slim_outl,
            "data_quality": status.get("data_quality", {}),
            "fort_monroe": slim_fort
        },
        "forecast": fcst_rows[:48] if fcst_rows else []
    }).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    return f"""<!DOCTYPE html>
<html lang="en" class="scroll-smooth">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Mathews County, VA Coastal Flood Monitor & Forecast</title>
  <meta name="description" content="Hyper-local real-time coastal flood prediction, interactive map, and 48-hour hydrograph for Mathews County, VA.">
  
  <!-- Tailwind CSS & FontAwesome -->
  <link rel="stylesheet" href="assets/tailwind.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css" integrity="sha384-t1nt8BQoYMLFN5p42tRAtuAAFQaCQODekUVeKKZrEnEyp4H2R0RHFz0KWpmj7i8g" crossorigin="anonymous">
  
  <!-- Chart.js -->
  <script src="assets/chart.umd.min.js"></script>

  <!-- Leaflet CSS & JS -->
  <link rel="stylesheet" href="assets/leaflet.css">
  <script src="assets/leaflet.js"></script>

  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');
    body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }}
    .font-mono {{ font-family: 'JetBrains Mono', monospace; }}
    #flood-map {{ height: 500px; z-index: 10; }}
    .leaflet-popup-content-wrapper {{ border-radius: 12px; box-shadow: 0 10px 25px -5px rgba(0,0,0,0.15); }}
  </style>
</head>
<body class="bg-slate-50 text-slate-900 min-h-screen flex flex-col antialiased">

  {navbar_html}

  <main id="main-content" class="flex-grow max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-8 w-full">

    {resident_ui.summary(status)}

    <!-- 5. 48-HOUR HYDROGRAPH & ENVIRONMENTAL DRIVERS -->
    <section data-current-safety class="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 class="text-lg font-bold text-slate-900 flex items-center gap-2">
            <i class="fa-solid fa-chart-line text-sky-600"></i>
            <span data-age-label data-last-label="Last saved water-level forecast">48-hour water-level forecast</span>
          </h2>
          <p class="text-xs sm:text-sm text-slate-500">
            Raw NOAA NWPS water-level guidance for the Ware River gauge (no local adjustment applied). The band shows an {_j('scenario-range', 'uncalibrated scenario range')}.
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-3 text-xs">
          <span class="flex items-center gap-1.5"><span class="w-3 h-0.5 bg-sky-600"></span> NOAA NWPS Stage</span>
          <span class="flex items-center gap-1.5"><span class="w-3.5 h-2 bg-sky-200/80 border border-sky-400 border-dashed rounded-[2px]"></span> Uncalibrated Scenario Band</span>
          <span class="flex items-center gap-1.5"><span class="w-3 h-0.5 bg-red-500 border-t border-dashed"></span> 3.99' Flood Threshold</span>
          <span class="flex items-center gap-1.5"><span style="display:inline-block;width:14px;height:8px;background:rgba(239,68,68,.25);border-radius:2px"></span> Water at or above ditch level</span>
        </div>
      </div>

      <div class="h-80 w-full relative">
        <canvas id="hydrographChart" role="img" aria-label="48-hour Ware River water-level forecast with uncalibrated scenarios. Hourly values are in the table below."></canvas>
      </div>

      <div class="text-[11px] text-slate-500 flex flex-wrap items-center justify-between pt-2 border-t border-slate-100 gap-2">
        <span class="flex items-center gap-1.5"><i class="fa-solid fa-circle-info text-sky-500"></i> Shaded band is an {_j('scenario-range', 'uncalibrated scenario range')}. It is not a statistical confidence interval or a guaranteed worst case.</span>
        <span class="font-mono text-slate-700 font-medium">Expected Peak: {peak_stage}' ({J_SCEN_CAP}: {peak_stage_q10}' to {peak_stage_q90}')</span>
      </div>
    </section>

    {resident_ui.forecast_table(status)}

    <!-- 3. INTERACTIVE LEAFLET FLOOD MAP SECTION -->
    <section data-current-safety id="map-section" class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div class="p-5 sm:p-6 border-b border-slate-200 flex flex-col lg:flex-row lg:items-center justify-between gap-4 bg-slate-50/50">
        <div>
          <div class="flex items-center gap-2">
            <h2 class="text-lg sm:text-xl font-bold text-slate-900">Blackwater &amp; Mobjack Bay Estates Real-Time Flood Map</h2>
            <span class="px-2.5 py-0.5 text-xs font-semibold bg-amber-100 text-amber-900 rounded-full font-mono">Community Monitoring Zone</span>
          </div>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">
            Hyper-local elevation monitoring enclosing <strong>Daniel Ave, Bayshore Ave, River Rd, and connecting neighborhood streets</strong>, using estimated elevations from USGS 1-meter LiDAR. Map colors are estimates, not verified road conditions.
          </p>
        </div>

        <!-- Controls: Quick Zoom & Forecast Toggle -->
        <div class="flex flex-wrap items-center gap-2">
          <!-- Quick Zoom Buttons -->
          <div class="flex items-center bg-slate-200/80 p-1 rounded-xl text-xs font-medium">
            <button id="btn-zoom-community" class="px-2.5 py-1.5 rounded-lg bg-white shadow-sm text-slate-900 font-semibold transition" title="Fit full community monitoring area">
              <i class="fa-solid fa-draw-polygon text-amber-600 mr-1"></i> Community Area
            </button>
            <button id="btn-zoom-property" class="px-2.5 py-1.5 rounded-lg text-slate-600 hover:text-slate-900 transition" title="Zoom to Daniel Ave Primary Benchmark">
              <i class="fa-solid fa-crosshairs text-sky-600 mr-1"></i> Focus Benchmark
            </button>
            <button id="btn-zoom-county" class="px-2.5 py-1.5 rounded-lg text-slate-600 hover:text-slate-900 transition" title="Zoom out to county sensor network">
              <i class="fa-solid fa-earth-americas text-slate-500 mr-1"></i> County View
            </button>
          </div>

          <!-- Forecast Mode Toggle -->
          <div class="flex items-center bg-slate-200/80 p-1 rounded-xl text-xs font-medium">
            <button id="btn-map-current" class="px-3 py-1.5 rounded-lg bg-white shadow-sm text-slate-900 font-semibold transition">
              <i class="fa-solid fa-location-dot text-emerald-600 mr-1"></i> Current ({stage} ft)
            </button>
            <button id="btn-map-peak" class="px-3 py-1.5 rounded-lg text-slate-600 hover:text-slate-900 transition">
              <i class="fa-solid fa-bolt text-amber-500 mr-1"></i> Peak 48h ({peak_stage} ft)
            </button>
          </div>
        </div>
      </div>

      <!-- The Leaflet Map Canvas -->
      <div class="relative">
        <div id="flood-map"></div>

        <!-- Floating Map Legend -->
        <div class="absolute bottom-5 right-5 z-[400] bg-white/95 backdrop-blur-md p-3.5 rounded-xl border border-slate-200 shadow-lg text-xs space-y-1.5 pointer-events-auto max-w-[220px]">
          <div class="font-bold text-slate-900 text-[11px] uppercase tracking-wider mb-1 flex items-center justify-between">
            <span>Risk Severity Legend</span>
            <i class="fa-solid fa-layer-group text-slate-400"></i>
          </div>
          <div class="flex items-center gap-2">
            <span class="w-4 h-0.5 border-t-2 border-dashed border-amber-500 shrink-0"></span>
            <span class="text-slate-700 font-medium text-[11px]">Community Boundary</span>
          </div>
          <div class="flex items-center gap-2">
            <span class="w-3.5 h-3.5 rounded bg-emerald-500 shrink-0"></span>
            <span class="text-slate-700 font-medium">No inundation estimated</span>
          </div>
          <div class="flex items-center gap-2">
            <span class="w-3.5 h-3.5 rounded bg-amber-500 shrink-0"></span>
            <span class="text-slate-700 font-medium">Low-spot flooding estimated</span>
          </div>
          <div class="flex items-center gap-2">
            <span class="w-3.5 h-3.5 rounded bg-orange-500 shrink-0"></span>
            <span class="text-slate-700 font-medium">Moderate flooding estimated</span>
          </div>
          <div class="flex items-center gap-2">
            <span class="w-3.5 h-3.5 rounded bg-red-600 shrink-0"></span>
            <span class="text-slate-700 font-medium">Severe flooding estimated</span>
          </div>
        </div>
      </div>

      <div class="p-4 bg-slate-50 border-t border-slate-200 text-xs text-slate-600 flex flex-wrap items-center justify-between gap-3">
        <div class="flex items-center gap-4">
          <span class="flex items-center gap-1.5"><i class="fa-solid fa-circle text-[8px] text-sky-600"></i> Click any sensor pin or property polygon on the map to view detailed depths and sensor readings.</span>
        </div>
        <div class="text-slate-400 text-[11px]">Basemap &copy; OpenStreetMap &amp; Esri (Zero API Key &bull; Open GIS)</div>
      </div>
    </section>

    <!-- 4. NEIGHBORHOOD STREET PASSABILITY MATRIX (DIRECTLY VISIBLE) -->
    <section data-current-safety class="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-5">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div>
          <h2 class="text-lg sm:text-xl font-bold text-slate-900 flex items-center gap-2">
            <i class="fa-solid fa-route text-sky-600"></i>
            Neighborhood Street Passability Matrix
          </h2>
          <p class="text-xs sm:text-sm text-slate-500 mt-0.5">
            Hyper-local USGS 1-meter LiDAR elevation thresholds across Mobjack Bay Estates &amp; Blackwater roads.
          </p>
          <div class="mt-2.5 text-xs text-slate-600 bg-sky-50/80 border border-sky-200/80 rounded-xl p-2.5 flex items-start gap-2">
            <i class="fa-solid fa-circle-info text-sky-600 mt-0.5 shrink-0"></i>
            <span><strong>Road Surface vs. Roadside Ditches:</strong> Modeled street depths reflect water on the traveled roadway and key access dips. Roadside ditch culverts sit 5–8 inches lower than paved road crowns and front yards, which is why roadside ditches fill with water well before roads or yards are covered.</span>
          </div>
        </div>
        <div class="text-xs font-mono bg-amber-50 text-amber-900 border border-amber-200/80 px-3 py-1.5 rounded-lg font-semibold self-start sm:self-auto shadow-xs">
          Ditch Tipping Point: 3.99' {J_MLLW}
        </div>
      </div>

      <!-- Street Cards Grid -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        {street_cards_html}
      </div>

      <!-- Sector Progress Bars in Progressive Disclosure -->
      <details class="pt-2 text-xs text-slate-600 border-t border-slate-100">
        <summary class="font-bold text-sky-700 cursor-pointer hover:underline py-1 flex items-center gap-1.5">
          <i class="fa-solid fa-stairs text-sky-600"></i>
          <span>View Property Sector LiDAR Cross-Section (Ditches, Driveway, Lawn, Garage High Ground)</span>
        </summary>
        <div class="space-y-3.5 pt-3 mt-2">
          {sector_bars_html}
        </div>
      </details>
    </section>

    <!-- 6. ENVIRONMENTAL SENSORS & PROSPECTIVE MODEL VERIFICATION -->
    <details class="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
      <summary class="text-base font-bold text-slate-900 cursor-pointer flex items-center justify-between">
        <span class="flex items-center gap-2">
          <i class="fa-solid fa-gauge-high text-sky-600"></i>
          Regional Weather, Tidal Forcing &amp; Sensor Telemetry
        </span>
        <span class="text-xs font-semibold text-sky-600 hover:underline">Toggle Telemetry</span>
      </summary>
      <div class="pt-4 space-y-6">
        <section class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-7 gap-3.5">
          <!-- Card 1: Yorktown Winds -->
          <div class="bg-slate-50/70 p-4 sm:p-5 rounded-xl border border-slate-200 shadow-xs space-y-1.5">
            <div class="flex items-center justify-between text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
              <span>Yorktown Winds</span>
              <i class="fa-solid fa-wind text-sky-500"></i>
            </div>
            <div class="text-2xl font-black text-slate-900 font-mono">
              {wind_spd} <span class="text-xs font-semibold text-slate-500">mph</span>
            </div>
            <div class="text-[11px] text-slate-600 flex items-center justify-between">
              <span>From {wind_dir} ({wind_deg}&deg;)</span>
              <span class="text-slate-400">G: {wind_gst} mph</span>
            </div>
          </div>

          <!-- Card 2: Along-Bay Wind Vector -->
          <div class="bg-slate-50/70 p-4 sm:p-5 rounded-xl border border-slate-200 shadow-xs space-y-1.5">
            <div class="flex items-center justify-between text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
              <span>Along-Bay Vector</span>
              <i class="fa-solid fa-compass text-blue-500"></i>
            </div>
            <div class="text-2xl font-black font-mono {'text-amber-600' if (along_bay if finite_number(along_bay) else 0) > 10 else 'text-slate-900'}">
              {along_bay} <span class="text-xs font-semibold text-slate-500">mph</span>
            </div>
            <div class="text-[11px] text-slate-500 truncate" title="Along-bay wind stress">
              {'Data unavailable' if not finite_number(along_bay) else 'Forcing water into Mobjack' if along_bay > 0 else 'Blowing water out to Atlantic'}
            </div>
          </div>

          <!-- Card 3: Barometric Pressure -->
          <div class="bg-slate-50/70 p-4 sm:p-5 rounded-xl border border-slate-200 shadow-xs space-y-1.5">
            <div class="flex items-center justify-between text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
              <span>Barometer</span>
              <i class="fa-solid fa-gauge-high text-indigo-500"></i>
            </div>
            <div class="text-2xl font-black text-slate-900 font-mono">
              {baro} <span class="text-xs font-semibold text-slate-500">mb</span>
            </div>
            <div class="text-[11px] text-slate-500 truncate">
              {'Data unavailable' if not finite_number(baro) else 'Low pressure (water rising)' if baro < 1010 else 'Normal atmospheric pressure'}
            </div>
          </div>

          <!-- Card 4: North Bay Surge (Windmill Point) -->
          <div class="bg-slate-50/70 p-4 sm:p-5 rounded-xl border border-slate-200 shadow-xs space-y-1.5">
            <div class="flex items-center justify-between text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
              <span>North Bay {J_SURG}</span>
              <i class="fa-solid fa-water-ladder text-cyan-500"></i>
            </div>
            <div class="text-2xl font-black font-mono {'text-amber-600' if (surge if finite_number(surge) else 0) > 1.0 else 'text-slate-900'}">
              +{surge} <span class="text-xs font-semibold text-slate-500">ft</span>
            </div>
            <div class="text-[11px] text-slate-500 truncate" title="Windmill Point (8636580)">
              Windmill Pt (8636580)
            </div>
          </div>

          <!-- Card 5: South Bay Surge (Sewells Point) -->
          <div class="bg-slate-50/70 p-4 sm:p-5 rounded-xl border border-slate-200 shadow-xs space-y-1.5">
            <div class="flex items-center justify-between text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
              <span>South Bay {J_SURG}</span>
              <i class="fa-solid fa-anchor text-blue-600"></i>
            </div>
            <div class="text-2xl font-black font-mono {'text-amber-600' if (sw_surge if finite_number(sw_surge) else 0) > 1.0 else 'text-slate-900'}">
              +{sw_surge} <span class="text-xs font-semibold text-slate-500">ft</span>
            </div>
            <div class="text-[11px] text-slate-500 truncate" title="Sewells Point / Norfolk (8638610)">
              Sewells Pt (8638610)
            </div>
          </div>

          <!-- Card 6: Bay Hydraulic Slope -->
          <div class="bg-slate-50/70 p-4 sm:p-5 rounded-xl border border-slate-200 shadow-xs space-y-1.5">
            <div class="flex items-center justify-between text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
              <span>{J_GRAD}</span>
              <i class="fa-solid fa-arrows-left-right-to-line text-emerald-600"></i>
            </div>
            <div class="text-2xl font-black font-mono {'text-amber-600' if (bay_grad if finite_number(bay_grad) else 0) >= 0.20 else 'text-slate-900'}">
              {'+' if (bay_grad if finite_number(bay_grad) else 0) > 0 else ''}{bay_grad} <span class="text-xs font-semibold text-slate-500">ft</span>
            </div>
            <div class="text-[11px] text-slate-500 truncate" title="{bay_dir}">
              {'South Inflow Head' if (bay_grad if finite_number(bay_grad) else 0) >= 0.20 else ('North Gradient' if (bay_grad if finite_number(bay_grad) else 0) <= -0.20 else 'Equilibrium')} (46 mi)
            </div>
          </div>

          <!-- Card 7: Fort Monroe Evaluation Sensor -->
          <div class="bg-purple-50/50 p-4 sm:p-5 rounded-xl border border-purple-200/80 shadow-xs space-y-1.5">
            <div class="flex items-center justify-between text-[11px] font-semibold text-purple-700 uppercase tracking-wider">
              <span>Fort Monroe Evaluation</span>
              <i class="fa-solid fa-flask text-purple-600"></i>
            </div>
            <div class="text-2xl font-black text-slate-900 font-mono">
              {fort_elev} <span class="text-xs font-semibold text-slate-500">ft {_j('navd88', 'NAVD')}</span>
            </div>
            <div class="text-[11px] text-slate-500 truncate" title="FTMV2 / USGS 0204289994: Candidate evaluation sensor">
              {fort_mllw} ft {J_MLLW} &bull; {'Live Ingested' if fort_fresh else 'Evaluation'}
            </div>
          </div>
        </section>

        {resident_ui.monitoring(status)}
      </div>
    </details>

    <!-- 7. REAL-TIME MOBILE FLOOD ALERTS CALLOUT -->
    <section id="alerts-section" class="bg-gradient-to-r from-slate-900 via-slate-800 to-sky-950 rounded-2xl text-white p-6 sm:p-7 border border-sky-800/50 shadow-md flex flex-col md:flex-row items-center justify-between gap-6">
      <div class="flex items-start sm:items-center gap-4">
        <div class="w-12 h-12 rounded-xl bg-sky-500/20 text-sky-400 border border-sky-500/30 flex items-center justify-center text-xl shrink-0 shadow-inner">
          <i class="fa-solid fa-bell"></i>
        </div>
        <div class="space-y-1">
          <div class="flex flex-wrap items-center gap-2">
            <h3 class="font-bold text-base sm:text-lg text-white">Get Audible Flood Warnings on Your Phone</h3>
            <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-400/20 text-amber-300 border border-amber-400/30">No subscription fee currently</span>
            <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-sky-500/20 text-sky-300 border border-sky-500/30">Zero Accounts</span>
          </div>
          <p class="text-xs sm:text-sm text-slate-300 max-w-2xl leading-relaxed">
            Stay informed about estimated flooding near Daniel Ave and Bayshore Ave. Push notifications sent <strong>when fresh forecasts first indicate a flood hazard</strong>. Subscribe to our public alert topic.
          </p>
        </div>
      </div>
      <div class="flex items-center gap-3 shrink-0 w-full md:w-auto justify-end">
        <a href="alerts.html" class="w-full md:w-auto px-5 py-2.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-sm shadow-md transition flex items-center justify-center gap-2 group">
          <i class="fa-solid fa-mobile-screen-button"></i>
          <span>Set Up Free Mobile Alerts</span>
          <i class="fa-solid fa-arrow-right text-xs group-hover:translate-x-1 transition-transform"></i>
        </a>
      </div>
    </section>

  </main>

  {footer_html}

  <!-- Embedded JSON Data -->
  <script id="flood-data" type="application/json">
    {embedded_data_json}
  </script>

  <!-- Interactive Map & Charts Logic -->
  <script>
{INDEX_JS}  </script>
</body>
</html>
"""
