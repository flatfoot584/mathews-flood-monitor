"""Status summary construction and forecast preservation (moved unchanged from ingest_realtime)."""
from runtime_safety import UNKNOWN_TIER
from runtime_safety import assess_status
from runtime_safety import compound_risk_tier
from datetime import datetime, timedelta, timezone
from runtime_safety import finite_number
from runtime_safety import is_recent
import json
import math
import micro_topography
import os

from ingestion.health import SOURCE_HEALTH
from ingestion.physics import DATUM_OFFSET_NAVD88_MLLW, EASTERN_TZ, FLOOD_STAGE_THRESHOLD, degrees_to_compass


def matched_surge(observed, predictions):
    """Subtract values at a common time, rather than unrelated latest readings."""
    predicted = {r["datetime_utc"]: r.get("water_level_ft") for r in predictions or []}
    for row in reversed(observed or []):
        actual = row.get("water_level_ft")
        tide = predicted.get(row["datetime_utc"])
        if finite_number(actual) and finite_number(tide):
            return round(actual - tide, 2)
    return None


def stage_trend_ft_per_hr(ware_obs, now_utc, window_hours=3):
    """Robust water-level rise rate over the trailing window.

    Compares the mean of the second half of the window against the first half,
    which is stabler than endpoints on noisy 6-minute gauge data. Returns None
    when there are too few readings to trust.
    """
    if not ware_obs:
        return None
    cutoff = now_utc - timedelta(hours=window_hours)
    pts = [(r["datetime_utc"], r["stage_mllw_ft"]) for r in ware_obs
           if isinstance(r.get("datetime_utc"), datetime) and finite_number(r.get("stage_mllw_ft"))
           and r["datetime_utc"] >= cutoff]
    if len(pts) < 4:
        return None
    pts.sort()
    mid = cutoff + timedelta(hours=window_hours / 2)
    early = [s for t, s in pts if t <= mid]
    late = [s for t, s in pts if t > mid]
    if not early or not late:
        return None
    return round((sum(late) / len(late) - sum(early) / len(early)) / (window_hours / 2), 3)


def generate_latest_status(
    ware_obs=None,
    yt_winds=None,
    yt_press=None,
    yt_temps=None,
    yt_water=None,
    yt_preds=None,
    wm_water=None,
    wm_preds=None,
    sw_water=None,
    sw_preds=None,
    nwps_fcst=None,
    fcst_timeline=None,
):
    """Construct structured JSON payload describing current status, micro-topography, bay hydraulic slope, and uncertainty outlook."""
    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(EASTERN_TZ)
    
    latest_ware = ware_obs[-1] if ware_obs else None
    current_stage = latest_ware.get("stage_mllw_ft") if latest_ware else None
    current_stage_time = (
        latest_ware["datetime_utc"].astimezone(EASTERN_TZ).strftime("%Y-%m-%d %H:%M:%S %Z")
        if (latest_ware and "datetime_utc" in latest_ware)
        else None
    )
    
    latest_wind = yt_winds[-1] if yt_winds else None
    latest_press = yt_press[-1] if yt_press else None
    latest_temp = yt_temps[-1] if yt_temps else None
    latest_yt_water = yt_water[-1] if yt_water else None
    latest_yt_pred = yt_preds[-1] if yt_preds else None
    
    latest_wm_water = wm_water[-1] if wm_water else None
    latest_wm_pred = wm_preds[-1] if wm_preds else None
    wm_surge = matched_surge(wm_water, wm_preds)
    latest_sw_water = sw_water[-1] if sw_water else None
    latest_sw_pred = sw_preds[-1] if sw_preds else None
    sw_surge = matched_surge(sw_water, sw_preds)

    bay_gradient = round(wm_surge - sw_surge, 2) if (wm_surge is not None and sw_surge is not None) else None
    bay_slope = round(bay_gradient / 46.2, 5) if bay_gradient is not None else None
    if bay_gradient is not None:
        if bay_gradient >= 0.20:
            bay_pressure_direction = "Southward Inflow Head (North Bay surge forcing water into Mobjack Bay)"
        elif bay_gradient <= -0.20:
            bay_pressure_direction = "Northward / Outflow Gradient"
        else:
            bay_pressure_direction = "Equilibrium (Near-zero gradient across bay)"
    else:
        bay_pressure_direction = "N/A"
        
    yt_surge = matched_surge(yt_water, yt_preds)

    data_quality_flags = []
    if (yt_surge is not None and wm_surge is not None
            and abs(yt_surge - wm_surge) > 0.75):
        # Nearby gauges disagreeing on surge is a data-quality signal, not a
        # forecast input: flag it for the bulletin instead of silently trusting one.
        data_quality_flags.append(
            f"Yorktown and Windmill Point surge residuals disagree by "
            f"{abs(yt_surge - wm_surge):.2f} ft; treat water-level readings cautiously.")

    w_spd = latest_wind.get("wind_speed_mph") if latest_wind else None
    w_dir = latest_wind.get("wind_dir_deg") if latest_wind else None
    along_bay = None
    cross_bay = None
    if w_spd is not None and w_dir is not None:
        bay_rad = math.radians(w_dir - 20)
        along_bay = round(w_spd * math.cos(bay_rad), 2)
        cross_bay = round(w_spd * math.sin(bay_rad), 2)
        
    current_eval = micro_topography.evaluate_compound_inundation(current_stage, rain_rolling_6h_in=0.0)
    current_tier, current_tier_label = compound_risk_tier(current_stage, current_eval)
    if not is_recent(current_stage_time, now_utc):
        current_tier, current_tier_label = UNKNOWN_TIER, "Unknown (gauge missing or stale)"
        current_eval = micro_topography.evaluate_compound_inundation(None)
    
    # 48h outlook analysis
    fcst_timeline = fcst_timeline or []
    stages_fcst = [r["forecast_stage_mllw_ft"] for r in fcst_timeline if isinstance(r.get("forecast_stage_mllw_ft"), (int, float))]
    peak_stage = max(stages_fcst) if stages_fcst else None
    peak_stage_time = None
    peak_timeline_item = None
    if peak_stage is not None:
        for r in fcst_timeline:
            if r.get("forecast_stage_mllw_ft") == peak_stage:
                peak_stage_time = r["timestamp_local"]
                peak_timeline_item = r
                break
                
    valid_rows = [r for r in fcst_timeline if finite_number(r.get("compound_flood_depth_in"))]
    depth_item = max(valid_rows, key=lambda r: r["compound_flood_depth_in"], default=None)
    hazard_item = max(valid_rows, key=lambda r: (r.get("risk_tier", -1),
                      max((v for k, v in r.items() if k.startswith("sector_") and k.endswith("depth_in") and finite_number(v)), default=0)), default=None)
    peak_compound_depth = depth_item["compound_flood_depth_in"] if depth_item else None
    peak_tier = hazard_item["risk_tier"] if hazard_item else UNKNOWN_TIER
    peak_tier_label = hazard_item["risk_label"] if hazard_item else "Unknown"
    hours_above_action = sum(1 for s in stages_fcst if s >= 4.0)

    stages_q10 = [r["forecast_stage_q10_ft"] for r in fcst_timeline if isinstance(r.get("forecast_stage_q10_ft"), (int, float))]
    stages_q90 = [r["forecast_stage_q90_ft"] for r in fcst_timeline if isinstance(r.get("forecast_stage_q90_ft"), (int, float))]
    peak_stage_q10 = max(stages_q10) if stages_q10 else None
    peak_stage_q90 = max(stages_q90) if stages_q90 else None
    peak_depth_q10 = max((r["compound_flood_depth_q10_in"] for r in fcst_timeline if finite_number(r.get("compound_flood_depth_q10_in"))), default=None)
    peak_depth_q90 = max((r["compound_flood_depth_q90_in"] for r in fcst_timeline if finite_number(r.get("compound_flood_depth_q90_in"))), default=None)
    
    status = {
        "status_generated_at_local": now_local.strftime("%Y-%m-%d %H:%M:%S %Z"),
        "status_generated_at_utc": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "source_health": SOURCE_HEALTH.copy(),
        "alerting_enabled": os.getenv("NTFY_ALERTS_ENABLED", "false").lower() == "true",
        "forecast_method": "Raw NOAA NWPS guidance (local wind adjustment removed after prospective verification; adjusted candidate archived as shadow); scenario bounds are not calibrated confidence intervals",
        "system_location": "Mathews County, Virginia (Ware River / Mobjack Bay Basin)",
        "data_quality_flags": data_quality_flags,
        "current_conditions": {
            "observation_timestamp_local": current_stage_time,
            "ware_river_stage_mllw_ft": current_stage,
            "ware_river_stage_navd88_ft": round(current_stage + DATUM_OFFSET_NAVD88_MLLW, 2) if current_stage is not None else None,
            "stage_trend_3h_ft_per_hr": stage_trend_ft_per_hr(ware_obs, now_utc),
            "action_stage_threshold_ft": 4.00,
            "flood_inundation_threshold_ft": FLOOD_STAGE_THRESHOLD,
            "estimated_local_flood_depth_in": current_eval["total_compound_depth_in"],
            "tidal_depth_in": current_eval["tidal_depth_in"],
            "pluvial_trapped_depth_in": current_eval["pluvial_trapped_depth_in"],
            "flood_risk_tier": current_tier,
            "flood_risk_label": current_tier_label,
            "vehicle_passability_code": current_eval["vehicle_passability_code"],
            "vehicle_passability": current_eval["vehicle_passability_label"],
            "vehicle_passability_desc": current_eval["vehicle_passability_desc"],
            "community_name": current_eval.get("community_name", "Mobjack Bay Estates & Blackwater Community"),
            "site_sectors": current_eval["sectors"],
            "community_streets": current_eval.get("streets", {}),
            "yorktown_wind_speed_mph": w_spd,
            "yorktown_wind_dir_deg": w_dir,
            "yorktown_wind_dir_cardinal": degrees_to_compass(w_dir) if w_dir is not None else "N/A",
            "yorktown_wind_gust_mph": latest_wind.get("wind_gust_mph") if latest_wind else None,
            "along_bay_wind_vector_mph": along_bay,
            "cross_bay_wind_vector_mph": cross_bay,
            "yorktown_baro_pressure_mb": latest_press.get("baro_mb") if latest_press else None,
            "yorktown_air_temp_f": latest_temp.get("air_temp_f") if latest_temp else None,
            "yorktown_water_level_mllw_ft": latest_yt_water.get("water_level_ft") if latest_yt_water else None,
            "yorktown_storm_surge_residual_ft": yt_surge,
            "windmill_point_water_level_mllw_ft": latest_wm_water.get("water_level_ft") if latest_wm_water else None,
            "windmill_point_storm_surge_residual_ft": wm_surge,
            "sewells_point_water_level_mllw_ft": latest_sw_water.get("water_level_ft") if latest_sw_water else None,
            "sewells_point_pred_tide_ft": latest_sw_pred.get("water_level_ft") if latest_sw_pred else None,
            "sewells_point_storm_surge_residual_ft": sw_surge,
            "bay_hydraulic_gradient_ft": bay_gradient,
            "bay_hydraulic_slope_ft_per_mile": bay_slope,
            "bay_hydraulic_pressure_direction": bay_pressure_direction
        },
        "forecast_48h_outlook": {
            "peak_forecast_stage_q10_ft": peak_stage_q10,
            "peak_forecast_stage_mllw_ft": peak_stage,
            "peak_forecast_stage_q90_ft": peak_stage_q90,
            "peak_forecast_stage_time_local": peak_stage_time,
            "peak_estimated_flood_depth_q10_in": peak_depth_q10,
            "peak_estimated_flood_depth_in": peak_compound_depth,
            "peak_estimated_flood_depth_q90_in": peak_depth_q90,
            "peak_risk_tier": peak_tier,
            "peak_risk_label": peak_tier_label,
            "peak_depth_time_local": depth_item["timestamp_local"] if depth_item else None,
            "peak_hazard_time_local": hazard_item["timestamp_local"] if hazard_item else None,
            "peak_vehicle_passability_code": hazard_item.get("vehicle_passability_code", "UNKNOWN") if hazard_item else "UNKNOWN",
            "peak_vehicle_passability": hazard_item["vehicle_passability"] if hazard_item else "UNKNOWN — DATA UNAVAILABLE",
            "hours_at_or_above_action_stage": hours_above_action,
            "scenario_range_summary": (
                f"Expected peak {peak_stage:.2f} ft (uncalibrated scenario range: {peak_stage_q10:.2f} ft [lower scenario] to {peak_stage_q90:.2f} ft [upper scenario]; depth {peak_depth_q10:.1f}\" to {peak_depth_q90:.1f}\")"
                if peak_stage is not None and peak_stage_q10 is not None else "N/A"
            ),
            "bay_hydraulic_slope_summary": (
                f"Current Bay Gradient: {bay_gradient:+.2f} ft ({bay_pressure_direction})"
                if bay_gradient is not None else "N/A"
            ),
            "advisory_summary": (
                "NO FLOODING EXPECTED: Water levels will remain inside normal tidal ditches and marsh channels."
                if peak_tier == 0 else
                f"FLOODING ADVISORY: Potential {peak_tier_label} with up to {peak_compound_depth} inches of water expected around {peak_stage_time}."
            )
        },
        "forecast_hourly_timeline": fcst_timeline
    }
    for url, health in status["source_health"].items():
        health["required"] = ("forecast/hourly" in url or url.endswith("/80,76")
                              or ("stageflow/forecast" in url and any(r.get("forecast_source") == "nwps" for r in fcst_timeline)))
    status["data_quality"] = assess_status(status, now_utc)
    if not status["data_quality"]["forecast_available"]:
        status["forecast_48h_outlook"]["advisory_summary"] = "Forecast incomplete or stale. Flooding cannot be ruled out; consult official forecasts and actual conditions."
    return status


def preserve_last_forecast(status, path):
    """Keep original forecast dates on total outages; never use fallback for alerts."""
    if any(finite_number(r.get('forecast_stage_mllw_ft')) for r in status.get('forecast_hourly_timeline', [])):
        return
    try:
        with open(path, encoding='utf-8') as stream:
            previous = json.load(stream)
    except (OSError, ValueError):
        return
    if any(finite_number(r.get('forecast_stage_mllw_ft')) for r in previous.get('forecast_hourly_timeline', [])):
        status['last_available_forecast'] = {
            'saved_at_utc': previous.get('status_generated_at_utc'),
            'forecast_issued_at_utc': previous.get('forecast_issued_at_utc'),
            'forecast_hourly_timeline': previous['forecast_hourly_timeline'],
            'forecast_48h_outlook': previous.get('forecast_48h_outlook', {}),
        }
    elif previous.get('last_available_forecast'):
        status['last_available_forecast'] = previous['last_available_forecast']
