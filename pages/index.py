"""Live monitor page (index.html / flood_dashboard.html). Split out of generate_dashboard.py unchanged (refactor step 1)."""
import json
import resident_ui
from runtime_safety import finite_number
from pages.common import TIER_STYLES, build_shared_footer, build_shared_navbar, display_value, safe_template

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
        st_inv_navd = st_info.get("invert_navd88_ft", round(st_inv_mllw - 1.64, 2))
        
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
    const escapeHTML = value => String(value ?? 'Unknown').replace(/[&<>"']/g, ch => ({{'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}}[ch]));
    const floodData = JSON.parse(document.getElementById('flood-data').textContent);
    const curr = floodData.status.current_conditions || {{}};
    const fort = floodData.status.fort_monroe || {{}};
    const outl = floodData.status.forecast_48h_outlook || {{}};
    const fcst = floodData.forecast || [];

    // 1. LEAFLET INTERACTIVE MAP — Centered on Daniel Ave Benchmark (37.420183, -76.406550)
    const map = L.map('flood-map', {{
      center: [37.420183, -76.406550],
      zoom: 14,
      scrollWheelZoom: false
    }});

    // Base tile layers (100% free, zero API key required, zero watermarks)
    const osmLayer = L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap</a> contributors'
    }}).addTo(map);

    const esriImagery = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
      maxZoom: 19,
      attribution: 'Tiles &copy; Esri, Maxar, Earthstar Geographics, USDA FSA, USGS, Aerogrid, IGN, IGP, and the GIS User Community'
    }});

    const esriTopo = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
      maxZoom: 19,
      attribution: 'Tiles &copy; Esri &mdash; USGS, NOAA'
    }});

    const esriOcean = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Ocean/World_Ocean_Base/MapServer/tile/{{z}}/{{y}}/{{x}}', {{
      maxZoom: 13,
      attribution: 'Tiles &copy; Esri &mdash; NOAA, GEBCO'
    }});

    // Add basemap layer control
    L.control.layers({{
      "OpenStreetMap (Streets & Water)": osmLayer,
      "High-Res Satellite (Esri Imagery)": esriImagery,
      "Esri Topographic": esriTopo,
      "Esri Marine / Ocean": esriOcean
    }}, null, {{ position: 'topright' }}).addTo(map);

    // Sensor Station Markers
    const wrvv2Marker = L.circleMarker([37.4082, -76.4714], {{
      radius: 9,
      fillColor: curr.ware_river_stage_mllw_ft >= 4.0 ? '#ea580c' : '#10b981',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.9
    }}).addTo(map);
    wrvv2Marker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Ware River near Schley (WRVV2)</div>
        <div class="text-xs text-slate-600">Primary Local Reference Gauge</div>
        <div class="text-base font-extrabold text-sky-900 font-mono">${{curr.ware_river_stage_mllw_ft || 'N/A'}} ft MLLW</div>
        <div class="text-[11px] text-slate-500">Flood Action Threshold: 3.99 ft</div>
      </div>
    `);

    const yorktownMarker = L.circleMarker([37.2267, -76.4789], {{
      radius: 8,
      fillColor: '#0284c7',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.85
    }}).addTo(map);
    yorktownMarker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Yorktown USCG Station (8637689)</div>
        <div class="text-xs text-slate-600">Primary Meteorological Reference</div>
        <div class="text-sm font-bold text-slate-900 font-mono">${{curr.yorktown_wind_speed_mph || 'N/A'}} mph from ${{escapeHTML(curr.yorktown_wind_dir_cardinal || 'N/A')}}</div>
        <div class="text-[11px] text-slate-500">Baro: ${{curr.yorktown_baro_pressure_mb || 'N/A'}} mb</div>
      </div>
    `);

    const windmillMarker = L.circleMarker([37.6150, -76.2900], {{
      radius: 8,
      fillColor: '#0d9488',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.85
    }}).addTo(map);
    windmillMarker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Windmill Point (8636580)</div>
        <div class="text-xs text-slate-600">Northern Bay Storm Surge Reference</div>
        <div class="text-sm font-bold text-slate-900 font-mono">+${{curr.windmill_point_storm_surge_residual_ft ?? 'Unknown'}} ft Surge Residual</div>
      </div>
    `);

    const sewellsMarker = L.circleMarker([36.9467, -76.3300], {{
      radius: 8,
      fillColor: '#2563eb',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.85
    }}).addTo(map);
    sewellsMarker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Sewells Point / Norfolk (8638610)</div>
        <div class="text-xs text-slate-600">Southern Bay Storm Surge Reference</div>
        <div class="text-sm font-bold text-slate-900 font-mono">+${{curr.sewells_point_storm_surge_residual_ft ?? 'Unknown'}} ft Surge Residual</div>
        <div class="text-[11px] text-slate-500">Paired with Windmill Pt across 46.2 mi for hydraulic slope</div>
      </div>
    `);

    const fortMarker = L.circleMarker([37.0042, -76.3006], {{
      radius: 8,
      fillColor: '#8b5cf6',
      color: '#ffffff',
      weight: 2,
      opacity: 1,
      fillOpacity: 0.85
    }}).addTo(map);
    fortMarker.bindPopup(`
      <div class="p-1 space-y-1">
        <div class="font-bold text-sm text-slate-900">Fort Monroe (FTMV2 / USGS 0204289994)</div>
        <div class="text-xs text-purple-700 font-semibold">Candidate Evaluation Sensor</div>
        <div class="text-sm font-bold text-slate-900 font-mono">${{fort.elevation_navd88_ft ?? 'N/A'}} ft NAVD88 (${{fort.water_level_mllw_ft ?? 'N/A'}} ft MLLW)</div>
        <div class="text-[11px] text-slate-500">Live measurements archived for prospective model validation.</div>
      </div>
    `);

    // Primary Ground-Truth Benchmark Marker (Daniel Ave & Blackwater Creek)
    const benchmarkMarker = L.circleMarker([37.420183, -76.406550], {{
      radius: 11,
      fillColor: '#f59e0b',
      color: '#ffffff',
      weight: 3,
      opacity: 1,
      fillOpacity: 0.95
    }}).addTo(map);

    benchmarkMarker.bindPopup(`
      <div class="p-1.5 space-y-1.5 min-w-[220px]">
        <div class="font-bold text-sm text-slate-900 flex items-center gap-1.5">
          <span class="text-amber-500 font-bold">&#9733;</span> Primary Observation Benchmark
        </div>
        <div class="text-xs text-slate-600 font-medium">Daniel Ave &bull; Blackwater, Mathews County</div>
        <div class="text-[11px] font-mono text-slate-500">Coords: 37.420183, -76.406550</div>
        <div class="text-xs font-mono text-slate-700 bg-slate-100 p-1 rounded">LiDAR Elevation: 2.76' NAVD88 (4.40' MLLW)</div>
        <div class="pt-1 border-t border-slate-100 flex items-baseline justify-between">
          <span class="text-xs text-slate-500">Current Depth:</span>
          <span class="text-base font-black text-sky-900 font-mono">${{curr.estimated_local_flood_depth_in ?? 'Unknown'}}"</span>
        </div>
        <div class="text-[11px] font-semibold ${{curr.estimated_local_flood_depth_in > 0 ? 'text-amber-600' : 'text-emerald-600'}}">
          Passability: ${{escapeHTML(curr.vehicle_passability || 'Unknown')}}
        </div>
      </div>
    `);

    // 1. Mobjack Bay Estates & Blackwater Community Monitored Perimeter (Yellow Boundary)
    const communityPerimeterCoords = [
      [37.4223, -76.4116], [37.4223, -76.4095], [37.4222, -76.4070],
      [37.422202, -76.407005], [37.422168, -76.406812], [37.422058, -76.406547],
      [37.421872, -76.406392], [37.421717, -76.406211], [37.421448, -76.406030],
      [37.421186, -76.406132], [37.420658, -76.405830], [37.420328, -76.405371],
      [37.419700, -76.404220], [37.419409, -76.404346], [37.418845, -76.404211],
      [37.418608, -76.403204], [37.418547, -76.404976], [37.418421, -76.405516],
      [37.418280, -76.406629], [37.418290, -76.407025], [37.418132, -76.408074],
      [37.418147, -76.409089], [37.418186, -76.409639], [37.417983, -76.410625],
      [37.418111, -76.411128], [37.4181, -76.4116], [37.4223, -76.4116]
    ];

    const perimeterPoly = L.polygon(communityPerimeterCoords, {{
      color: '#eab308', // Amber/Yellow matching user highlight
      weight: 3.5,
      dashArray: '8, 6',
      fillColor: '#fef08a',
      fillOpacity: 0.08
    }}).addTo(map);

    perimeterPoly.bindPopup(`
      <div class="p-1.5 space-y-1">
        <div class="font-bold text-sm text-amber-900 flex items-center gap-1.5">
          <i class="fa-solid fa-shield-halved text-amber-600"></i>
          Community Flood Monitoring Zone
        </div>
        <div class="text-xs text-slate-700 font-medium">Mobjack Bay Estates &amp; Blackwater Peninsula</div>
        <div class="text-[11px] text-slate-500">Enclosing Daniel Ave, Bayshore Ave, River Rd, and interior connecting cross streets.</div>
        <div class="text-[11px] font-mono text-slate-600 bg-amber-50 p-1 rounded border border-amber-200">Calibrated to USGS 1-meter LiDAR on dry land.</div>
      </div>
    `);

    // 2. Community Micro-Topography Land Elevation Zones (100% on Dry Land — Seamless Tiling, Zero Gaps, Zero in Water)
    const communityZones = [
      {{
        name: "Bayshore Waterfront Ditches & Shoreline Swales",
        elev: 3.99,
        desc: "Lowest swales and roadside ditch culverts along Bayshore Ave. First to overflow at 3.99 ft.",
        coords: [
          [37.4184, -76.4116], [37.4184, -76.4092], [37.4185, -76.4073],
          [37.4186, -76.4054], [37.4186, -76.4047], [37.4187, -76.4038],
          [37.418608, -76.403204], [37.418547, -76.404976], [37.418421, -76.405516],
          [37.418280, -76.406629], [37.418290, -76.407025], [37.418132, -76.408074],
          [37.418147, -76.409089], [37.418186, -76.409639], [37.417983, -76.410625],
          [37.418111, -76.411128], [37.4181, -76.4116], [37.4184, -76.4116]
        ]
      }},
      {{
        name: "Lower Residential Blocks (Allview / Hobday / New Little St South)",
        elev: 4.15,
        desc: "Southern residential parcels and lower cross street dips (1 to 4 inches standing water).",
        coords: [
          [37.4194, -76.4116], [37.4194, -76.4054],
          [37.4186, -76.4054], [37.4185, -76.4073], [37.4184, -76.4092],
          [37.4184, -76.4116]
        ]
      }},
      {{
        name: "Daniel Ave Central Spine & Julian St (Benchmark Corridor)",
        elev: 4.40,
        desc: "Primary community artery & Observation Benchmark. Sedans blocked when water exceeds 4 inches.",
        coords: [
          [37.4206, -76.4116], [37.4206, -76.4070], [37.420658, -76.405830],
          [37.420328, -76.405371], [37.419700, -76.404220], [37.419409, -76.404346],
          [37.418845, -76.404211], [37.418608, -76.403204],
          [37.4187, -76.4038], [37.4186, -76.4047], [37.4186, -76.4054],
          [37.4194, -76.4054], [37.4194, -76.4116]
        ]
      }},
      {{
        name: "Upper Residential Grounds & Northern Lots",
        elev: 4.60,
        desc: "Elevated residential lawns and northern lots along Daniel Ave. Do not enter flooded roads, regardless of vehicle clearance.",
        coords: [
          [37.4223, -76.4116], [37.4223, -76.4095], [37.4222, -76.4070],
          [37.4206, -76.4070], [37.4206, -76.4116]
        ]
      }},
      {{
        name: "Ridge High Ground Pads & Northern Home Footprints",
        elev: 4.90,
        desc: "Elevated building footprint and highest ground along community ridge north of River Road. Safe from moderate tides.",
        coords: [
          [37.4222, -76.4070],
          [37.422202, -76.407005], [37.422168, -76.406812], [37.422058, -76.406547],
          [37.421872, -76.406392], [37.421717, -76.406211], [37.421448, -76.406030],
          [37.421186, -76.406132], [37.420658, -76.405830],
          [37.4206, -76.4070]
        ]
      }}
    ];

    // 3. Community Street Network Centerlines with Verified Street Names & On-Map Labels
    const communityStreetData = {{
      "Bayshore Ave": {{
        fullName: "Bayshore Avenue",
        elev: 3.75,
        desc: "Southern waterfront roadway. West & east dips flood first.",
        coords: [
          [37.418612, -76.405419], [37.41858, -76.405771], [37.418556, -76.406277],
          [37.418525, -76.406948], [37.41852, -76.406995], [37.418469, -76.407802],
          [37.418451, -76.408076], [37.418417, -76.408605], [37.418403, -76.409227]
        ]
      }},
      "Julian St": {{
        fullName: "Julian Street",
        elev: 3.78,
        desc: "Connecting street between Daniel Ave and Bayshore Ave.",
        coords: [
          [37.420307, -76.407368], [37.419501, -76.407203], [37.419026, -76.407095],
          [37.41852, -76.406995]
        ]
      }},
      "Mobjack St": {{
        fullName: "Mobjack Street",
        elev: 3.82,
        desc: "Eastern connector between Daniel Ave/River Rd and Bayshore Ave.",
        coords: [
          [37.420142, -76.405689], [37.420096, -76.405699], [37.420036, -76.405699],
          [37.419961, -76.405691], [37.418612, -76.405419]
        ]
      }},
      "Daniel Ave": {{
        fullName: "Daniel Avenue",
        elev: 4.40,
        desc: "Main community spine. Primary Observation Benchmark at 4.40 ft.",
        coords: [
          [37.418612, -76.405419], [37.418614, -76.405388], [37.418638, -76.405025],
          [37.41864, -76.404743], [37.418698, -76.404708], [37.419085, -76.404812],
          [37.41964, -76.405232], [37.420138, -76.40569], [37.420183, -76.406550],
          [37.420307, -76.407368], [37.42026, -76.408129], [37.420215, -76.408918],
          [37.420186, -76.409627], [37.420128, -76.410866], [37.42012, -76.411600]
        ]
      }},
      "Allview St": {{
        fullName: "Allview Street",
        elev: 4.13,
        desc: "Western interior cross street. Shallow puddling above 4.13 ft.",
        coords: [
          [37.418403, -76.409227], [37.418605, -76.409328], [37.419033, -76.409405],
          [37.419515, -76.409495], [37.420186, -76.409627]
        ]
      }},
      "River Rd (at Daniel Ave)": {{
        fullName: "River Road (at Daniel Ave)",
        elev: 3.59,
        desc: "Northern shoreline access road. Critical intersection at Daniel Ave dips ~2 inches lower than Bayshore (3.59' MLLW / 1.95' NAVD88); floods first.",
        coords: [
          [37.420183, -76.406550], [37.420375, -76.406297], [37.420803, -76.406602]
        ]
      }},
      "River Rd (North Ridge)": {{
        fullName: "River Road (North Ridge)",
        elev: 4.53,
        desc: "Elevated northern ridge road (4.53' MLLW / 2.89' NAVD88). Sits high along residential pads; remains passable during moderate tides.",
        coords: [
          [37.420803, -76.406602], [37.421278, -76.406765], [37.421438, -76.406817],
          [37.421918, -76.407001], [37.421975, -76.407028]
        ]
      }},
      "Hobday St": {{
        fullName: "Hobday Street",
        elev: 4.22,
        desc: "Interior cross street between Daniel Ave & Bayshore Ave.",
        coords: [
          [37.42026, -76.408129], [37.419952, -76.408083], [37.4194, -76.407984],
          [37.418841, -76.407868], [37.418469, -76.407802]
        ]
      }},
      "New Little St": {{
        fullName: "New Little Street",
        elev: 4.23,
        desc: "Interior cross street rising towards Daniel Ave northern ridge.",
        coords: [
          [37.420215, -76.408918], [37.419698, -76.408835], [37.419093, -76.408721],
          [37.418767, -76.40865], [37.418417, -76.408605]
        ]
      }},
      "Matthews St": {{
        fullName: "Matthews Street",
        elev: 3.75,
        desc: "North residential access off Daniel Ave. Dips at entrance to match Bayshore flood levels (3.75' MLLW / 2.11' NAVD88).",
        coords: [
          [37.420307, -76.407368], [37.420319, -76.40717], [37.419648, -76.407127]
        ]
      }},
      "Bunny Rabbit Ln": {{
        fullName: "Bunny Rabbit Lane",
        elev: 4.45,
        desc: "Western community boundary road on elevated ridge.",
        coords: [
          [37.420128, -76.410866], [37.419844, -76.410825], [37.41937, -76.410734],
          [37.418645, -76.410585], [37.418322, -76.410533]
        ]
      }}
    }};

    let zoneLayers = [];
    let streetLayers = [];

    function renderCommunityMap(stageVal, streetAssessment = null) {{
      const unknownStage = stageVal == null || !Number.isFinite(stageVal);
      zoneLayers.forEach(l => map.removeLayer(l));
      zoneLayers = [];
      streetLayers.forEach(l => map.removeLayer(l));
      streetLayers = [];

      // 1. Render Elevation Zones (Dry land)
      communityZones.forEach(z => {{
        let color = '#10b981'; // Green
        let depthIn = 0;
        let statusTxt = unknownStage ? 'Unknown — data unavailable' : 'No modeled tidal inundation';
        if (unknownStage) color = '#64748b';

        if (!unknownStage && stageVal >= z.elev) {{
          depthIn = Math.round((stageVal - z.elev) * 12 * 10) / 10;
          if (depthIn < 4) {{
            color = '#f59e0b'; // Yellow / Nuisance
            statusTxt = `Nuisance Water (${{depthIn}}" deep)`;
          }} else if (depthIn < 8) {{
            color = '#ea580c'; // Orange / Moderate
            statusTxt = `Submerged (${{depthIn}}" deep) - Sedans Blocked`;
          }} else {{
            color = '#dc2626'; // Red / Severe
            statusTxt = `Severe Inundation (${{depthIn}}" deep)`;
          }}
        }} else if (!unknownStage && z.elev - stageVal < 0.25) {{
          color = '#f59e0b';
          statusTxt = 'Caution: Water within 3 inches of bank';
        }}

        const poly = L.polygon(z.coords, {{
          color: color,
          weight: 1.5,
          fillColor: color,
          fillOpacity: 0.45
        }}).addTo(map);

        poly.bindPopup(`
          <div class="p-1.5 space-y-1">
            <div class="font-bold text-sm text-slate-900">${{z.name}}</div>
            <div class="text-xs text-slate-600 font-medium">${{z.desc}}</div>
            <div class="text-xs font-mono text-slate-500">LiDAR Ground Invert: ${{z.elev}}' MLLW (${{(z.elev - 1.64).toFixed(2)}}' NAVD88)</div>
            <div class="text-xs font-bold pt-1 border-t border-slate-100" style="color: ${{color}}">Status: ${{statusTxt}}</div>
          </div>
        `);
        zoneLayers.push(poly);
      }});

      // 2. Render Street Corridors with Permanent On-Map Labels
      const normName = s => String(s || '').toLowerCase()
        .replace(/\b(ave|avenue)\b/g, 'ave')
        .replace(/\b(st|street)\b/g, 'st')
        .replace(/\b(rd|road)\b/g, 'rd')
        .replace(/\b(ln|lane)\b/g, 'ln')
        .trim();

      const lookupAssessment = (shortName, fullName) => {{
        if (!streetAssessment) return null;
        if (streetAssessment[shortName]) return streetAssessment[shortName];
        if (fullName && streetAssessment[fullName]) return streetAssessment[fullName];
        const target1 = normName(shortName);
        const target2 = normName(fullName);
        for (const [k, v] of Object.entries(streetAssessment)) {{
          const kn = normName(k);
          if (kn === target1 || kn === target2) return v;
        }}
        return null;
      }};

      for (const [stName, stData] of Object.entries(communityStreetData)) {{
        const fullTitle = stData.fullName || stName;
        let stColor = '#059669'; // Emerald
        let stDepth = 0;
        let stStatus = unknownStage ? 'Unknown — data unavailable' : 'No modeled tidal inundation';
        if (unknownStage) stColor = '#64748b';

        if (!unknownStage && stageVal >= stData.elev) {{
          stDepth = Math.round((stageVal - stData.elev) * 12 * 10) / 10;
          if (stDepth < 3.5) {{
            stColor = '#d97706'; // Amber
            stStatus = `Caution: Puddles / Ditch Full (${{stDepth}}")`;
          }} else if (stDepth < 7.5) {{
            stColor = '#ea580c'; // Orange
            stStatus = `Flooded Road — Do Not Drive (${{stDepth}}")`;
          }} else {{
            stColor = '#dc2626'; // Red
            stStatus = `Critical — Impassable Deep Water (${{stDepth}}")`;
          }}
        }}

        const assessment = lookupAssessment(stName, stData.fullName);
        if (assessment) {{
          stDepth = assessment.depth_in;
          stStatus = escapeHTML(assessment.status);
          stColor = ({{ GREEN: '#059669', YELLOW: '#d97706', ORANGE: '#ea580c', RED: '#dc2626', UNKNOWN: '#64748b' }})[assessment.code] || '#64748b';
        }}
        const line = L.polyline(stData.coords, {{
          color: stColor,
          weight: 5,
          opacity: 0.9,
          lineJoin: 'round'
        }}).addTo(map);

        line.bindPopup(`
          <div class="p-1.5 space-y-1">
            <div class="font-bold text-sm text-slate-900 flex items-center gap-1.5">
              <i class="fa-solid fa-road text-slate-500"></i> ${{escapeHTML(fullTitle)}}
            </div>
            <div class="text-xs text-slate-600">${{escapeHTML(stData.desc)}}</div>
            <div class="text-xs font-mono text-slate-500">Elevation: ${{stData.elev}}' MLLW (${{(stData.elev - 1.64).toFixed(2)}}' NAVD88)</div>
            <div class="text-xs font-bold pt-1 border-t border-slate-100" style="color: ${{stColor}}">Live Passability: ${{stStatus}}</div>
          </div>
        `);
        streetLayers.push(line);
      }}
    }}

    // Initial render with current conditions
    renderCommunityMap(floodData.status.data_quality.current_available ? Number(curr.ware_river_stage_mllw_ft) : null, curr.community_streets);

    // Toggle button handlers
    const btnCurrent = document.getElementById('btn-map-current');
    const btnPeak = document.getElementById('btn-map-peak');

    btnCurrent.addEventListener('click', () => {{
      btnCurrent.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
      btnCurrent.classList.remove('text-slate-600');
      btnPeak.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
      btnPeak.classList.add('text-slate-600');
      renderCommunityMap(floodData.status.data_quality.current_available ? Number(curr.ware_river_stage_mllw_ft) : null, curr.community_streets);
    }});

    btnPeak.addEventListener('click', () => {{
      btnPeak.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
      btnPeak.classList.remove('text-slate-600');
      btnCurrent.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
      btnCurrent.classList.add('text-slate-600');
      const timeline = floodData.status.forecast_hourly_timeline || floodData.forecast || [];
      const peakRow = timeline.find(row => row.timestamp_local === outl.peak_hazard_time_local);
      renderCommunityMap(floodData.status.data_quality.forecast_available && peakRow ? Number(peakRow.forecast_stage_mllw_ft) : null, peakRow?.community_streets);
    }});

    // Quick Zoom Button Handlers
    const btnZoomComm = document.getElementById('btn-zoom-community');
    const btnZoomProp = document.getElementById('btn-zoom-property');
    const btnZoomCounty = document.getElementById('btn-zoom-county');

    if (btnZoomComm) {{
      btnZoomComm.addEventListener('click', () => {{
        btnZoomComm.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
        btnZoomComm.classList.remove('text-slate-600');
        if (btnZoomProp) {{
          btnZoomProp.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomProp.classList.add('text-slate-600');
        }}
        if (btnZoomCounty) {{
          btnZoomCounty.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomCounty.classList.add('text-slate-600');
        }}
        map.fitBounds(perimeterPoly.getBounds().pad(0.06), {{ duration: 1.2 }});
        perimeterPoly.openPopup();
      }});
    }}

    if (btnZoomProp) {{
      btnZoomProp.addEventListener('click', () => {{
        btnZoomProp.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
        btnZoomProp.classList.remove('text-slate-600');
        if (btnZoomComm) {{
          btnZoomComm.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomComm.classList.add('text-slate-600');
        }}
        if (btnZoomCounty) {{
          btnZoomCounty.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomCounty.classList.add('text-slate-600');
        }}
        map.flyTo([37.420183, -76.406550], 16, {{ duration: 1.2 }});
        benchmarkMarker.openPopup();
      }});
    }}

    if (btnZoomCounty) {{
      btnZoomCounty.addEventListener('click', () => {{
        btnZoomCounty.classList.add('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
        btnZoomCounty.classList.remove('text-slate-600');
        if (btnZoomComm) {{
          btnZoomComm.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomComm.classList.add('text-slate-600');
        }}
        if (btnZoomProp) {{
          btnZoomProp.classList.remove('bg-white', 'shadow-sm', 'font-semibold', 'text-slate-900');
          btnZoomProp.classList.add('text-slate-600');
        }}
        map.flyTo([37.28, -76.38], 10, {{ duration: 1.2 }});
      }});
    }}

    // 2. Water-level chart with uncalibrated scenarios
    const ctx = document.getElementById('hydrographChart').getContext('2d');
    const labels = fcst.map(r => {{
      const d = r.timestamp_local || '';
      return d ? d.slice(5,10) + ' ' + (d.split(' ')[1] || '').slice(0,5) : d;
    }});
    const stageData = fcst.map(r => r.forecast_stage_mllw_ft === "" || r.forecast_stage_mllw_ft == null ? null : Number(r.forecast_stage_mllw_ft));
    const stageDataQ10 = fcst.map(r => r.forecast_stage_q10_ft === "" || r.forecast_stage_q10_ft == null ? null : Number(r.forecast_stage_q10_ft));
    const stageDataQ90 = fcst.map(r => r.forecast_stage_q90_ft === "" || r.forecast_stage_q90_ft == null ? null : Number(r.forecast_stage_q90_ft));
    const rainData = fcst.map(r => parseFloat(r.rain_forecast_hourly_in || 0));
    const thresholdData = fcst.map(() => 3.99);

    const dayAndPeak = {{
      id: 'dayAndPeak',
      beforeDatasetsDraw(chart) {{
        const area = chart.chartArea; if (!area) return;
        const x = chart.scales.x, c = chart.ctx;
        const step = stageData.length > 1 ? (x.getPixelForValue(1) - x.getPixelForValue(0)) : 10;
        c.save();
        c.fillStyle = 'rgba(239, 68, 68, 0.10)';
        let start = null;
        for (let i = 0; i <= stageData.length; i++) {{
          const wet = i < stageData.length && stageData[i] != null && stageData[i] >= 3.99;
          if (wet && start === null) start = i;
          if (!wet && start !== null) {{
            const x0 = x.getPixelForValue(start) - step / 2, x1 = x.getPixelForValue(i - 1) + step / 2;
            c.fillRect(Math.max(area.left, x0), area.top, Math.min(area.right, x1) - Math.max(area.left, x0), area.bottom - area.top);
            start = null;
          }}
        }}
        c.restore();
      }},
      afterDatasetsDraw(chart) {{
        const area = chart.chartArea; if (!area) return;
        const x = chart.scales.x, y = chart.scales.y, c = chart.ctx;
        c.save();
        c.strokeStyle = 'rgba(100, 116, 139, 0.55)'; c.fillStyle = '#475569';
        c.font = '600 11px sans-serif'; c.setLineDash([4, 4]);
        fcst.forEach((r, i) => {{
          const parts = (r.timestamp_local || '').split(' ');
          if (i === 0 || (parts[1] || '').slice(0, 2) === '00') {{
            const px = x.getPixelForValue(i);
            if (i > 0) {{ c.beginPath(); c.moveTo(px, area.top); c.lineTo(px, area.bottom); c.stroke(); }}
            const day = new Date((parts[0] || '') + 'T12:00:00').toLocaleDateString('en-US', {{ weekday: 'short' }});
            c.fillText(day, px + 4, area.top + 12);
          }}
        }});
        c.setLineDash([]);
        let pi = -1;
        stageData.forEach((v, i) => {{ if (v != null && (pi < 0 || v > stageData[pi])) pi = i; }});
        if (pi >= 0) {{
          const px = x.getPixelForValue(pi), py = y.getPixelForValue(stageData[pi]);
          c.fillStyle = '#b91c1c'; c.beginPath(); c.arc(px, py, 5, 0, Math.PI * 2); c.fill();
          const label = 'Peak ' + stageData[pi].toFixed(1) + ' ft';
          const w = c.measureText(label).width;
          c.font = '700 12px sans-serif';
          c.fillText(label, Math.min(Math.max(px - w / 2, area.left), area.right - w - 4), Math.max(area.top + 28, py - 10));
        }}
        c.restore();
      }}
    }};

    new Chart(ctx, {{
      type: 'line',
      plugins: [dayAndPeak],
      data: {{
        labels: labels,
        datasets: [
          {{
            label: 'Upper scenario (uncalibrated)',
            data: stageDataQ90,
            borderColor: 'rgba(2, 132, 199, 0.35)',
            borderDash: [3, 3],
            borderWidth: 1.5,
            pointRadius: 0,
            fill: false,
            tension: 0.35,
            yAxisID: 'y'
          }},
          {{
            label: 'Uncalibrated Scenario Band',
            data: stageDataQ10,
            borderColor: 'rgba(2, 132, 199, 0.35)',
            borderDash: [3, 3],
            borderWidth: 1.5,
            pointRadius: 0,
            fill: '-1', // fills to dataset 0 (stageDataQ90)
            backgroundColor: 'rgba(2, 132, 199, 0.15)',
            tension: 0.35,
            yAxisID: 'y'
          }},
          {{
            label: 'NOAA NWPS Stage (ft MLLW)',
            data: stageData,
            borderColor: '#0284c7',
            backgroundColor: 'transparent',
            fill: false,
            tension: 0.35,
            borderWidth: 2.8,
            pointRadius: 2,
            pointHoverRadius: 5,
            yAxisID: 'y'
          }},
          {{
            label: 'Flood Threshold (3.99 ft)',
            data: thresholdData,
            borderColor: '#ef4444',
            borderWidth: 2,
            borderDash: [5, 5],
            fill: false,
            pointRadius: 0,
            yAxisID: 'y'
          }},
          {{
            type: 'bar',
            label: 'Hourly Rain (in)',
            data: rainData,
            backgroundColor: 'rgba(14, 165, 233, 0.4)',
            yAxisID: 'y1'
          }}
        ]
      }},
      options: {{
        responsive: true,
        maintainAspectRatio: false,
        interaction: {{ mode: 'index', intersect: false }},
        plugins: {{
          legend: {{ position: 'top', labels: {{ boxWidth: 12, font: {{ size: 11 }} }} }}
        }},
        scales: {{
          x: {{ grid: {{ display: false }}, ticks: {{ maxTicksLimit: 12, font: {{ size: 10 }} }} }},
          y: {{
            title: {{ display: true, text: 'Stage (ft MLLW)', font: {{ size: 11 }} }},
            min: 1.0,
            max: Math.max(5.5, Math.ceil(Math.max(...stageDataQ90, ...stageData, 4.5))),
            grid: {{ color: '#f1f5f9' }}
          }},
          y1: {{
            position: 'right',
            title: {{ display: true, text: 'Rain (in)', font: {{ size: 11 }} }},
            min: 0,
            max: 2.0,
            grid: {{ display: false }}
          }}
        }}
      }}
    }});
  </script>
</body>
</html>
"""
