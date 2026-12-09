"""Hourly alignment of observations (moved unchanged from ingest_realtime)."""
from runtime_safety import compound_risk_tier
from datetime import datetime, timedelta, timezone
import math
import micro_topography

from ingestion.physics import DATUM_OFFSET_NAVD88_MLLW, EASTERN_TZ


def aggregate_hourly_observations(ware_obs, yt_winds, yt_press, yt_temps, yt_water, yt_preds, wm_water, wm_preds, sw_water=None, sw_preds=None, lookback_hours=48):
    """Aggregate 6-min observations into hourly rows matching the training schema, including bay hydraulic slope."""
    now_utc = datetime.now(timezone.utc)
    start_utc = (now_utc - timedelta(hours=lookback_hours)).replace(minute=0, second=0, microsecond=0)
    
    def group_by_hour(records, val_key):
        grouped = {}
        for r in (records or []):
            hr_dt = r["datetime_utc"].replace(minute=0, second=0, microsecond=0)
            if hr_dt not in grouped:
                grouped[hr_dt] = []
            if isinstance(r, dict) and r.get(val_key) is not None:
                grouped[hr_dt].append(r[val_key])
        return grouped
    
    ware_grouped = group_by_hour(ware_obs, "stage_mllw_ft")
    
    yt_wind_grouped = {}
    for r in yt_winds:
        hr_dt = r["datetime_utc"].replace(minute=0, second=0, microsecond=0)
        if hr_dt not in yt_wind_grouped:
            yt_wind_grouped[hr_dt] = {"speeds": [], "dirs": [], "gusts": []}
        yt_wind_grouped[hr_dt]["speeds"].append(r["wind_speed_mph"])
        if r.get("wind_dir_deg") is not None:
            yt_wind_grouped[hr_dt]["dirs"].append(r["wind_dir_deg"])
        yt_wind_grouped[hr_dt]["gusts"].append(r["wind_gust_mph"])
        
    yt_press_grouped = group_by_hour(yt_press, "baro_mb")
    yt_temps_grouped = group_by_hour(yt_temps, "air_temp_f")
    yt_water_grouped = group_by_hour(yt_water, "water_level_ft")
    yt_preds_grouped = group_by_hour(yt_preds, "water_level_ft")
    wm_water_grouped = group_by_hour(wm_water, "water_level_ft")
    wm_preds_grouped = group_by_hour(wm_preds, "water_level_ft")
    sw_water_grouped = group_by_hour(sw_water, "water_level_ft")
    sw_preds_grouped = group_by_hour(sw_preds, "water_level_ft")
    
    curr = start_utc
    hourly_rows = []
    
    while curr <= now_utc:
        dt_local = curr.astimezone(EASTERN_TZ)
        
        # Ware river
        w_stages = ware_grouped.get(curr, [])
        ware_mean = round(sum(w_stages) / len(w_stages), 2) if w_stages else None
        ware_max = round(max(w_stages), 2) if w_stages else None
        ware_navd88 = round(ware_mean + DATUM_OFFSET_NAVD88_MLLW, 2) if ware_mean is not None else None
        
        # Yorktown wind
        w_info = yt_wind_grouped.get(curr)
        w_spd = round(sum(w_info["speeds"]) / len(w_info["speeds"]), 2) if (w_info and w_info["speeds"]) else None
        w_dir = round(math.degrees(math.atan2(
            sum(math.sin(math.radians(d)) for d in w_info["dirs"]),
            sum(math.cos(math.radians(d)) for d in w_info["dirs"]))) % 360, 1) if (w_info and w_info["dirs"]) else None
        w_gst = round(max(w_info["gusts"]), 2) if (w_info and w_info["gusts"]) else None
        
        # Physical wind vectors
        u_wind = None
        v_wind = None
        along_bay_wind = None
        cross_bay_wind = None
        if w_spd is not None and w_dir is not None:
            rad = math.radians(w_dir)
            u_wind = round(-w_spd * math.sin(rad), 2)
            v_wind = round(-w_spd * math.cos(rad), 2)
            bay_rad = math.radians(w_dir - 20)
            along_bay_wind = round(w_spd * math.cos(bay_rad), 2)
            cross_bay_wind = round(w_spd * math.sin(bay_rad), 2)
            
        press_list = yt_press_grouped.get(curr, [])
        baro = round(sum(press_list) / len(press_list), 1) if press_list else None
        
        temp_list = yt_temps_grouped.get(curr, [])
        temp_f = round(sum(temp_list) / len(temp_list), 1) if temp_list else None
        
        yt_pred_list = yt_preds_grouped.get(curr, [])
        yt_pred = round(sum(yt_pred_list) / len(yt_pred_list), 3) if yt_pred_list else None
        
        wm_ver_list = wm_water_grouped.get(curr, [])
        wm_ver = round(sum(wm_ver_list) / len(wm_ver_list), 3) if wm_ver_list else None
        
        wm_pred_list = wm_preds_grouped.get(curr, [])
        wm_pred = round(sum(wm_pred_list) / len(wm_pred_list), 3) if wm_pred_list else None
        
        wm_surge = round(wm_ver - wm_pred, 3) if (wm_ver is not None and wm_pred is not None) else None

        # Sewells Point (8638610) & Bay Hydraulic Slope
        sw_ver_list = sw_water_grouped.get(curr, [])
        sw_ver = round(sum(sw_ver_list) / len(sw_ver_list), 3) if sw_ver_list else None

        sw_pred_list = sw_preds_grouped.get(curr, [])
        sw_pred = round(sum(sw_pred_list) / len(sw_pred_list), 3) if sw_pred_list else None

        sw_surge = round(sw_ver - sw_pred, 3) if (sw_ver is not None and sw_pred is not None) else None
        bay_grad = round(wm_surge - sw_surge, 3) if (wm_surge is not None and sw_surge is not None) else None
        bay_slope = round(bay_grad / 46.2, 5) if bay_grad is not None else None
        
        # Micro-topographical evaluation
        eval_res = micro_topography.evaluate_compound_inundation(ware_mean, rain_rolling_6h_in=0.0)
        tier_num, tier_lbl = compound_risk_tier(ware_mean, eval_res)
        
        row = {
            "timestamp_utc": curr.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "timestamp_local": dt_local.strftime("%Y-%m-%d %H:%M:%S %Z"),
            "year": dt_local.year,
            "month": dt_local.month,
            "day": dt_local.day,
            "hour": dt_local.hour,
            "ware_river_stage_mllw_ft": ware_mean if ware_mean is not None else "",
            "ware_river_stage_max_ft": ware_max if ware_max is not None else "",
            "ware_river_stage_navd88_ft": ware_navd88 if ware_navd88 is not None else "",
            "yorktown_wind_speed_mph": w_spd if w_spd is not None else "",
            "yorktown_wind_dir_deg": w_dir if w_dir is not None else "",
            "yorktown_wind_gust_mph": w_gst if w_gst is not None else "",
            "yorktown_baro_mb": baro if baro is not None else "",
            "yorktown_air_temp_f": temp_f if temp_f is not None else "",
            "wind_u_mph": u_wind if u_wind is not None else "",
            "wind_v_mph": v_wind if v_wind is not None else "",
            "along_bay_wind_mph": along_bay_wind if along_bay_wind is not None else "",
            "cross_bay_wind_mph": cross_bay_wind if cross_bay_wind is not None else "",
            "yorktown_pred_tide_ft": yt_pred if yt_pred is not None else "",
            "windmill_pred_tide_ft": wm_pred if wm_pred is not None else "",
            "windmill_ver_water_ft": wm_ver if wm_ver is not None else "",
            "windmill_surge_ft": wm_surge if wm_surge is not None else "",
            "sewells_point_water_level_mllw_ft": sw_ver if sw_ver is not None else "",
            "sewells_point_pred_tide_ft": sw_pred if sw_pred is not None else "",
            "sewells_point_surge_ft": sw_surge if sw_surge is not None else "",
            "bay_hydraulic_gradient_ft": bay_grad if bay_grad is not None else "",
            "bay_hydraulic_slope_ft_per_mile": bay_slope if bay_slope is not None else "",
            "estimated_flood_depth_in": eval_res["total_compound_depth_in"],
            "is_flooded": ("" if eval_res["total_compound_depth_in"] is None else "TRUE" if eval_res["total_compound_depth_in"] > 0 else "FALSE"),
            "flood_risk_tier": tier_num,
            "flood_risk_label": tier_lbl,
            "community_streets": eval_res["streets"],
            "vehicle_passability_code": eval_res["vehicle_passability_code"],
            "vehicle_passability": eval_res["vehicle_passability_label"],
            "driveway_depth_in": eval_res["sectors"]["main_driveway"]["depth_in"]
        }
        hourly_rows.append(row)
        curr += timedelta(hours=1)
        
    return hourly_rows


def add_fort_hourly(hourly, observations):
    grouped = {}
    for row in observations:
        hour = row["datetime_utc"].replace(minute=0, second=0, microsecond=0)
        grouped.setdefault(hour, []).append(row["elevation_navd88_ft"])
    for row in hourly:
        stamp = datetime.strptime(row["timestamp_utc"], "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc)
        values = grouped.get(stamp, [])
        row["fort_monroe_elevation_navd88_ft"] = round(sum(values) / len(values), 3) if values else ""
    return hourly
