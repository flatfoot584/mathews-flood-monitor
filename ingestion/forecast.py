"""48-hour hybrid forecast timeline (moved unchanged from ingest_realtime)."""
from runtime_safety import compound_risk_tier
from datetime import datetime, timedelta, timezone
from runtime_safety import finite_number
import math
import micro_topography

from ingestion.physics import EASTERN_TZ


def build_forecast_timeline(nwps_fcst, nws_fcst, yt_pred_fcst, wm_pred_fcst, qpf_map, sewells_pred_fcst=None, max_hours=48):
    """
    Build multi-model forward 48-hour timeline with:
    1. Hybrid Hydrodynamic–ML Residual Modeling with Bay Hydraulic Push
    2. Quantile Regression Uncertainty Envelope (10th, 50th, 90th percentiles)
    3. Compound Pluvial + Tidal Inundation
    4. Multi-Sector Micro-Topographical Elevation Depths
    """
    now_utc = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    end_utc = now_utc + timedelta(hours=max_hours)
    
    nwps_map = {r["datetime_utc"].replace(minute=0, second=0, microsecond=0): r["forecast_stage_mllw_ft"] for r in nwps_fcst}
    nws_map = {r["datetime_utc"].replace(minute=0, second=0, microsecond=0): r for r in nws_fcst}
    yt_pred_map = {r["datetime_utc"].replace(minute=0, second=0, microsecond=0): r["water_level_ft"] for r in (yt_pred_fcst or []) if r.get("water_level_ft") is not None}
    wm_pred_map = {r["datetime_utc"].replace(minute=0, second=0, microsecond=0): r["water_level_ft"] for r in (wm_pred_fcst or []) if r.get("water_level_ft") is not None}
    sw_pred_map = {r["datetime_utc"].replace(minute=0, second=0, microsecond=0): r["water_level_ft"] for r in (sewells_pred_fcst or []) if r.get("water_level_ft") is not None}
    
    timeline = []
    curr = now_utc
    hourly_rain_history = [qpf_map.get(now_utc - timedelta(hours=h), 0.0) for h in range(5, 0, -1)]
    
    while curr <= end_utc:
        dt_local = curr.astimezone(EASTERN_TZ)
        nwps_stage = nwps_map.get(curr)
        nws_item = nws_map.get(curr, {})
        yt_pred = yt_pred_map.get(curr)
        wm_pred = wm_pred_map.get(curr)
        sw_pred = sw_pred_map.get(curr)
        
        lead_hours = max(0.0, (curr - now_utc).total_seconds() / 3600.0)
        
        wind_spd = nws_item.get("wind_speed_mph")
        wind_dir = nws_item.get("wind_dir_deg")
        # NWS legitimately omits direction for explicit 0 mph forecasts.
        # Calm wind has a known zero vector, without inventing a bearing.
        calm_wind = finite_number(wind_spd) and wind_spd == 0
        weather_available = (bool(nws_item) and finite_number(wind_spd) and wind_spd >= 0
                             and (calm_wind or finite_number(wind_dir)))
        along_bay = None
        cross_bay = None
        along_stress = 0.0
        if calm_wind:
            along_bay = cross_bay = 0.0
        elif weather_available:
            bay_rad = math.radians(wind_dir - 20)
            along_bay = round(wind_spd * math.cos(bay_rad), 2)
            cross_bay = round(wind_spd * math.sin(bay_rad), 2)
            along_stress = math.copysign(along_bay ** 2, along_bay)
            
        # Rainfall tracking (QPF in inches)
        rain_in = qpf_map.get(curr, 0.0)
        hourly_rain_history.append(rain_in)
        # 6-hour rolling accumulation
        rolling_rain_6h = round(sum(hourly_rain_history[-6:]), 2)

        # Multi-Station Hydraulic Slope Estimation:
        # Northerly winds stack water in northern bay, creating downward hydraulic pressure head into Mobjack Bay
        along_bay_val = along_bay or 0.0
        forward_bay_gradient = round((0.015 * along_bay_val) + (0.0004 * along_stress), 3) if along_bay is not None else 0.0
        if wm_pred is not None and sw_pred is not None:
            forward_hydraulic_gradient = round(forward_bay_gradient + 0.08 * (wm_pred - sw_pred), 2)
        else:
            forward_hydraulic_gradient = round(forward_bay_gradient, 2)
            
        hydraulic_push = round(max(0.0, forward_hydraulic_gradient) * 0.12, 3)

        # Operational stage selection (raw NWPS; adjusted candidate kept as shadow)
        shadow_adjusted_stage = None
        if nwps_stage is not None:
            # Operational guidance is the raw NWPS stage. Prospective verification
            # (985 issued rows, Oct 2026) showed the wind/hydraulic add-on made
            # forecasts worse, most of all when the add-on was large (MAE 0.41 vs
            # 0.15 ft at >= +0.3 ft), because NWPS already includes wind forcing.
            # The old adjusted value is kept as a shadow candidate only.
            local_wind_adj = round((0.012 * (along_bay or 0.0)) + (0.0006 * along_stress), 3)
            shadow_adjusted_stage = round(max(0.5, nwps_stage + local_wind_adj + hydraulic_push), 2)
            hybrid_stage = round(max(0.5, nwps_stage), 2)
        elif yt_pred is not None:
            # Fallback to statistical ML forecast model
            hybrid_stage = round(0.735 * yt_pred + 0.02 * (along_bay or 0.0) + 1.1 + hydraulic_push, 2)
        else:
            hybrid_stage = None

        # Heuristic scenario envelope (legacy Q10/Q90 field names retained for compatibility)
        # Lead time growth factor: meteorological uncertainty widens over 48 hours
        lead_growth = 0.08 * math.sqrt(lead_hours / 24.0)
        wind_expansion = 0.02 * max(0.0, ((wind_spd or 0.0) - 15.0) / 10.0)
        
        q10_offset = -0.18 - lead_growth - wind_expansion
        q90_offset = 0.22 + lead_growth + wind_expansion

        if hybrid_stage is not None:
            stage_q10 = round(max(0.2, hybrid_stage + q10_offset), 2)
            stage_q90 = round(hybrid_stage + q90_offset, 2)
        else:
            stage_q10 = None
            stage_q90 = None

        # Compound Inundation & Micro-Topography
        eval_res = micro_topography.evaluate_compound_inundation(hybrid_stage, rolling_rain_6h)
        tier_num, tier_lbl = compound_risk_tier(hybrid_stage, eval_res)

        # Scenario bounds use the same rainfall contribution as the central estimate.
        depth_q10 = micro_topography.evaluate_compound_inundation(stage_q10, rolling_rain_6h)["total_compound_depth_in"]
        depth_q90 = micro_topography.evaluate_compound_inundation(stage_q90, rolling_rain_6h)["total_compound_depth_in"]
        
        timeline.append({
            "weather_available": weather_available,
            "precipitation_available": curr in qpf_map,
            "forecast_source": "nwps" if nwps_stage is not None else "tide_fallback" if yt_pred is not None else "unavailable",
            "timestamp_utc": curr.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "timestamp_local": dt_local.strftime("%Y-%m-%d %H:%M:%S %Z"),
            "forecast_stage_q10_ft": stage_q10 if stage_q10 is not None else "",
            "forecast_stage_mllw_ft": hybrid_stage if hybrid_stage is not None else "",
            "forecast_stage_q90_ft": stage_q90 if stage_q90 is not None else "",
            "nwps_raw_stage_ft": nwps_stage if nwps_stage is not None else "",
            "shadow_adjusted_stage_ft": shadow_adjusted_stage if shadow_adjusted_stage is not None else "",
            "compound_flood_depth_q10_in": depth_q10,
            "compound_flood_depth_in": eval_res["total_compound_depth_in"],
            "compound_flood_depth_q90_in": depth_q90,
            "tidal_depth_in": eval_res["tidal_depth_in"],
            "pluvial_trapped_depth_in": eval_res["pluvial_trapped_depth_in"],
            "rain_forecast_hourly_in": rain_in,
            "rain_rolling_6h_in": rolling_rain_6h,
            "bay_hydraulic_gradient_ft": forward_hydraulic_gradient,
            "risk_tier": tier_num,
            "risk_label": tier_lbl,
            "community_streets": eval_res["streets"],
            "vehicle_passability_code": eval_res["vehicle_passability_code"],
            "vehicle_passability": eval_res["vehicle_passability_label"],
            "vehicle_passability_desc": eval_res["vehicle_passability_desc"],
            "sector_ditches_depth_in": eval_res["sectors"]["ditches"]["depth_in"],
            "sector_road_depth_in": eval_res["sectors"]["road_apron"]["depth_in"],
            "sector_driveway_depth_in": eval_res["sectors"]["main_driveway"]["depth_in"],
            "sector_yard_depth_in": eval_res["sectors"]["yard_lawn"]["depth_in"],
            "sector_garage_depth_in": eval_res["sectors"]["garage_foundation"]["depth_in"],
            "nws_wind_speed_mph": wind_spd if wind_spd is not None else "",
            "nws_wind_dir_deg": wind_dir if wind_dir is not None else "",
            "nws_wind_cardinal": "Calm" if calm_wind else nws_item.get("wind_dir_cardinal", ""),
            "along_bay_wind_mph": along_bay if along_bay is not None else "",
            "cross_bay_wind_mph": cross_bay if cross_bay is not None else "",
            "nws_short_forecast": nws_item.get("short_forecast", ""),
            "nws_temp_f": nws_item.get("temp_f", ""),
            "nws_pop_pct": nws_item.get("pop_percent", 0),
            "yorktown_pred_tide_ft": yt_pred if yt_pred is not None else "",
            "windmill_pred_tide_ft": wm_pred if wm_pred is not None else "",
            "sewells_pred_tide_ft": sw_pred if sw_pred is not None else ""
        })
        curr += timedelta(hours=1)
        
    return timeline
