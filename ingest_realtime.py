#!/usr/bin/env python3
"""
ingest_realtime.py — Real-Time Hydrological & Meteorological Ingestion Pipeline
for Mathews County, Virginia Flood Prediction System.

Incorporates:
1. Real-time multi-network sensor ingestion (NOAA NWPS, NOAA CO-OPS, NWS AKQ)
2. Hybrid Hydrodynamic–ML Residual Modeling (blends NOAA NWPS CBOFS stage with local wind stress ML correction)
3. Compound Pluvial + Tidal Inundation Physics (precipitation backwater entrapment)
4. Multi-Sector Micro-Topographical Elevation Mapping (Ditches, Driveway Apron, Main Driveway, Yard, Garage)
5. Vehicle Passability Evaluation Matrix (Sedans vs. SUVs vs. Impassable)

Outputs:
- latest_status.json: Complete real-time status summary and multi-sector risk evaluation
- realtime_recent_observations.csv: Hourly-aligned recent observations (same schema as merged training dataset)
- forecast_48h.csv: Hourly forward forecast table (48 hours ahead)

Author: Antigravity Assistant for Mathews County Flood Prediction Project
"""

import os
import sys
import json
import time
import argparse
import hashlib
import re
from pathlib import Path
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone
import concurrent.futures

from runtime_safety import assess_status, atomic_write_json, finite_number, is_recent  # noqa: F401 (assess_status: kept for callers/tests)
from forecast_verification import archive_and_verify

# Moved to ingestion/ (refactor step 3). Everything below is re-exported (hence noqa) so existing imports,
# patches and tests keep working; main() and the fetch_* functions stay here.
from ingestion.health import SOURCE_HEALTH, _HEALTH_LOCK  # noqa: F401
from ingestion.physics import (COMPASS_DIRS, DATUM_OFFSET_NAVD88_MLLW, EASTERN_TZ, FLOOD_STAGE_THRESHOLD,
                               STAGE_TO_DEPTH_INTERCEPT, STAGE_TO_DEPTH_SLOPE, degrees_to_compass,
                               estimate_flood_depth_in, get_risk_tier)  # noqa: F401
from ingestion.hourly import add_fort_hourly, aggregate_hourly_observations  # noqa: F401
from ingestion.forecast import build_forecast_timeline  # noqa: F401
from ingestion.status import generate_latest_status, matched_surge, preserve_last_forecast, stage_trend_ft_per_hr  # noqa: F401
from ingestion.archive import compact_csv_row, compact_streets, update_archive_observations, write_csv  # noqa: F401

FORECAST_ISSUED_AT = None

# Timezone standard

# Physical thresholds & empirical models


def fetch_json(url, max_retries=3, backoff=2.0, timeout=15):
    """Cache successful public API responses; expose cached data age explicitly."""
    cache_dir = Path(os.getenv("FLOOD_CACHE_DIR", ".cache/api"))
    parsed = urllib.parse.urlsplit(url)
    parameters = urllib.parse.parse_qs(parsed.query)
    window = ""
    if "begin_date" in parameters:
        try:
            begin = datetime.strptime(parameters["begin_date"][0], "%Y%m%d %H:%M").replace(tzinfo=timezone.utc)
            window = "future" if begin >= datetime.now(timezone.utc) - timedelta(hours=1) else "past"
        except ValueError:
            window = "unknown"
    stable_query = urllib.parse.urlencode(sorted((key, values[0]) for key, values in parameters.items()
                                              if key not in ("begin_date", "end_date")))
    cache_key = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, stable_query, "")) + window
    cache_file = cache_dir / (hashlib.sha256(cache_key.encode()).hexdigest() + ".json")
    request = urllib.request.Request(url, headers={"User-Agent": "MathewsCountyFloodStudy/1.1"})
    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
                if not isinstance(payload, dict) or "error" in payload or payload.get("status", 200) in (400, 404, 500):
                    raise ValueError("API returned an error payload")
            stamp = datetime.now(timezone.utc).isoformat()
            with _HEALTH_LOCK:
                SOURCE_HEALTH[url] = {"available": True, "cached": False, "retrieved_at_utc": stamp}
            try:
                atomic_write_json(cache_file, {"retrieved_at_utc": stamp, "payload": payload})
            except OSError:
                print("[WARN] Could not persist API cache.", file=sys.stderr)
            return payload
        except (urllib.error.URLError, OSError, ValueError, TimeoutError):
            if attempt + 1 < max_retries:
                time.sleep(backoff * (attempt + 1))
    try:
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        fresh = is_recent(cached.get("retrieved_at_utc"))
        with _HEALTH_LOCK:
            SOURCE_HEALTH[url] = {"available": fresh, "cached": True,
                                  "retrieved_at_utc": cached.get("retrieved_at_utc")}
        if not fresh:
            # Never serve a stale cached response as live data. Outages are
            # handled explicitly (preserve_last_forecast) with clear labeling.
            print("[WARN] API unavailable and cached response is stale; treating as unavailable.", file=sys.stderr)
            return None
        print("[WARN] API unavailable; using a timestamped cached response.", file=sys.stderr)
        return cached["payload"]
    except (OSError, ValueError, KeyError):
        with _HEALTH_LOCK:
            SOURCE_HEALTH[url] = {"available": False, "cached": False}
        print("[WARN] API unavailable and no valid cached response exists.", file=sys.stderr)
        return None


def fetch_nwps_wrvv2_observed():
    """Fetch observed 6-min stage from NOAA NWPS API for WRVV2."""
    url = "https://api.water.noaa.gov/nwps/v1/gauges/WRVV2/stageflow/observed"
    data = fetch_json(url)
    if not data or "data" not in data:
        return []
    records = []
    for item in data.get("data", []):
        valid_time_str = item.get("validTime")
        stage = item.get("primary")
        if not valid_time_str or stage is None or stage == -999:
            continue
        try:
            stage = float(stage)
            if not finite_number(stage):
                continue
            dt_utc = datetime.fromisoformat(valid_time_str.replace("Z", "+00:00"))
        except (TypeError, ValueError):
            continue
        records.append({
            "datetime_utc": dt_utc,
            "stage_mllw_ft": float(stage),
            "stage_navd88_ft": round(float(stage) + DATUM_OFFSET_NAVD88_MLLW, 2)
        })
    records.sort(key=lambda x: x["datetime_utc"])
    return records

def fetch_nwps_wrvv2_forecast():
    """Fetch forecast stage hydrograph from NOAA NWPS API for WRVV2."""
    url = "https://api.water.noaa.gov/nwps/v1/gauges/WRVV2/stageflow/forecast"
    global FORECAST_ISSUED_AT
    data = fetch_json(url)
    FORECAST_ISSUED_AT = data.get("issuedTime") if data else None
    if not data or "data" not in data:
        return []
    records = []
    for item in data.get("data", []):
        valid_time_str = item.get("validTime")
        stage = item.get("primary")
        if not valid_time_str or stage is None or stage == -999:
            continue
        try:
            stage = float(stage)
            if not finite_number(stage):
                continue
            dt_utc = datetime.fromisoformat(valid_time_str.replace("Z", "+00:00"))
        except (TypeError, ValueError):
            continue
        records.append({
            "datetime_utc": dt_utc,
            "forecast_stage_mllw_ft": float(stage),
            "forecast_stage_navd88_ft": round(float(stage) + DATUM_OFFSET_NAVD88_MLLW, 2)
        })
    records.sort(key=lambda x: x["datetime_utc"])
    return records

def fetch_fort_monroe_observed():
    """FTMV2 primary values are MLLW; metadata specifies NAVD88 = MLLW - 1.70.
    Keep this station conversion separate from Ware River's 1.64 ft offset.
    This is an optional evaluation sensor, never a required safety input.
    """
    url = "https://api.water.noaa.gov/nwps/v1/gauges/FTMV2/stageflow/observed"
    payload = fetch_json(url)
    if not payload or payload.get("primaryUnits") != "ft":
        return []
    records = []
    for row in payload.get("data", []):
        value = row.get("primary")
        if not finite_number(value) or value == -999:
            continue
        try:
            dt = datetime.fromisoformat(row["validTime"].replace("Z", "+00:00"))
        except (KeyError, ValueError, TypeError):
            continue
        records.append({"datetime_utc": dt, "elevation_navd88_ft": round(value - 1.70, 3),
                        "water_level_mllw_ft": value,
                        "received_at_utc": row.get("generatedTime")})
    return sorted(records, key=lambda r: r["datetime_utc"])


def fetch_official_alerts():
    url = "https://api.weather.gov/alerts/active?point=37.420183,-76.406550"
    payload = fetch_json(url, max_retries=2)
    health = SOURCE_HEALTH.get(url, {})
    items = []
    for feature in (payload or {}).get("features", []):
        props = feature.get("properties", {})
        items.append({"event": props.get("event"), "headline": props.get("headline"),
                      "effective": props.get("effective"), "expires": props.get("expires"),
                      "severity": props.get("severity")})
    return {"available": bool(payload and health.get("available")),
            "retrieved_at_utc": health.get("retrieved_at_utc"), "alerts": items,
            "source": "https://www.weather.gov/akq/"}


def fetch_coops_product(station, product, begin_dt_utc, end_dt_utc, datum="mllw"):
    """Fetch NOAA CO-OPS data product for a given station and time window."""
    base_url = "https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
    begin_str = begin_dt_utc.strftime("%Y%m%d %H:%M").replace(" ", "%20")
    end_str = end_dt_utc.strftime("%Y%m%d %H:%M").replace(" ", "%20")
    url = (f"{base_url}?begin_date={begin_str}&end_date={end_str}&station={station}"
           f"&product={product}&datum={datum}&units=english&time_zone=gmt"
           f"&application=MathewsFloodStudy&format=json")
    
    data = fetch_json(url)
    if not data:
        return []
    
    key = "predictions" if product == "predictions" else "data"
    raw_list = data.get(key, [])
    records = []
    for item in raw_list:
        t_str = item.get("t")
        if not t_str:
            continue
        try:
            dt_utc = datetime.strptime(t_str, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            # One malformed record must never kill the whole feed.
            continue
        rec = {"datetime_utc": dt_utc}

        if product == "wind":
            try:
                speed_raw = item.get("s")
                if speed_raw in (None, ""):
                    continue  # never fabricate calm from a missing reading
                rec["wind_speed_mph"] = round(float(speed_raw) * 1.15078, 2)
                dir_raw = item.get("d")
                rec["wind_dir_deg"] = round(float(dir_raw), 1) if dir_raw not in (None, "") else None
                gust_str = item.get("g")
                rec["wind_gust_mph"] = round(float(gust_str) * 1.15078, 2) if gust_str not in (None, "") else rec["wind_speed_mph"]
            except (ValueError, TypeError):
                continue
        elif product == "air_pressure":
            try:
                rec["baro_mb"] = round(float(item.get("v")), 1)
            except (ValueError, TypeError):
                continue
        elif product == "air_temperature":
            try:
                rec["air_temp_f"] = round(float(item.get("v")), 1)
            except (ValueError, TypeError):
                continue
        elif product in ("water_level", "predictions"):
            try:
                rec["water_level_ft"] = round(float(item.get("v")), 3)
            except (ValueError, TypeError):
                continue
                
        if any(not finite_number(value) for key, value in rec.items() if key != "datetime_utc"):
            continue
        records.append(rec)
    records.sort(key=lambda x: x["datetime_utc"])
    return records

def fetch_nws_hourly_forecast():
    """Fetch NWS hourly forecast for grid AKQ 80,76 (Ware River / Mathews County)."""
    url = "https://api.weather.gov/gridpoints/AKQ/80,76/forecast/hourly"
    data = fetch_json(url)
    if not data or "properties" not in data or "periods" not in data["properties"]:
        return []
    
    periods = data["properties"]["periods"]
    records = []
    for p in periods:
        start_str = p.get("startTime")
        if not start_str:
            continue
        try:
            dt = datetime.fromisoformat(start_str)
        except (ValueError, TypeError):
            # One malformed period must never kill the whole forecast.
            continue
        dt_utc = dt.astimezone(timezone.utc)
        
        # Parse wind speed
        spd_str = p.get("windSpeed", "") or ""
        digits = [float(x) for x in "".join([c if c.isdigit() or c == "." else " " for c in spd_str]).split()]
        wind_spd = sum(digits) / len(digits) if digits else None
        
        wind_dir_cardinal = p.get("windDirection", "") or ""
        wind_dir_deg = COMPASS_DIRS.get(wind_dir_cardinal.upper())
        temp_f = p.get("temperature")
        pop = p.get("probabilityOfPrecipitation", {}).get("value", 0) or 0
        short_fcst = p.get("shortForecast", "")
        
        records.append({
            "datetime_utc": dt_utc,
            "wind_speed_mph": round(wind_spd, 1) if wind_spd is not None else None,
            "wind_dir_deg": wind_dir_deg,
            "wind_dir_cardinal": wind_dir_cardinal,
            "temp_f": temp_f,
            "pop_percent": pop,
            "short_forecast": short_fcst
        })
    records.sort(key=lambda x: x["datetime_utc"])
    return records

def parse_duration(text):
    """Parse fixed ISO 8601 day/hour/minute/second durations, rejecting months."""
    match = re.fullmatch(r"P(?:(\d+(?:\.\d+)?)D)?(?:T(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?)?", text)
    if not match or not any(match.groups()):
        raise ValueError("Unsupported duration")
    days, hours, minutes, seconds = (float(v or 0) for v in match.groups())
    result = timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)
    if result.total_seconds() <= 0 or result > timedelta(days=14):
        raise ValueError("Invalid forecast duration")
    return result


def fetch_nws_qpf_map():
    """Distribute interval rainfall by hourly overlap, preserving total volume."""
    data = fetch_json("https://api.weather.gov/gridpoints/AKQ/80,76")
    values = (data or {}).get("properties", {}).get("quantitativePrecipitation", {}).get("values", [])
    rain_by_hour = {}
    for item in values:
        try:
            value = item.get("value")
            if not finite_number(value) or value < 0:
                continue
            start_text, duration_text = item["validTime"].split("/")
            start = datetime.fromisoformat(start_text.replace("Z", "+00:00")).astimezone(timezone.utc)
            duration = parse_duration(duration_text)
            end = start + duration
            hour = start.replace(minute=0, second=0, microsecond=0)
            while hour < end:
                overlap = (min(end, hour + timedelta(hours=1)) - max(start, hour)).total_seconds()
                if overlap > 0:
                    rain_by_hour[hour] = rain_by_hour.get(hour, 0.0) + value / 25.4 * overlap / duration.total_seconds()
                hour += timedelta(hours=1)
        except (KeyError, TypeError, ValueError):
            continue
    return rain_by_hour


def main():
    parser = argparse.ArgumentParser(description="Fetch real-time hydrological & meteorological data for Mathews County flood prediction.")
    parser.add_argument("--hours", type=int, default=48, help="Number of past observation hours to aggregate (default: 48)")
    parser.add_argument("--json-out", type=str, default="latest_status.json", help="Path to write latest status JSON")
    parser.add_argument("--obs-csv-out", type=str, default="realtime_recent_observations.csv", help="Path to write hourly recent observations CSV")
    parser.add_argument("--archive-csv-out", type=str, default="archive_hourly_observations.csv", help="Path to cumulative continuous archive CSV")
    parser.add_argument("--fcst-csv-out", type=str, default="forecast_48h.csv", help="Path to write 48h forecast CSV")
    parser.add_argument("--quiet", action="store_true", help="Suppress verbose stdout output")
    args = parser.parse_args()

    def log(msg):
        if not args.quiet:
            print(msg)

    log("=" * 72)
    log("MATHEWS COUNTY, VA — ADVANCED REAL-TIME FLOOD INGESTION PIPELINE")
    log("=" * 72)

    now_utc = datetime.now(timezone.utc)
    begin_dt_utc = now_utc - timedelta(hours=args.hours + 2)
    end_dt_utc = now_utc
    forward_end_utc = now_utc + timedelta(days=3)

    log(f"[*] Querying real-time sensor networks (concurrent) for window: {begin_dt_utc.strftime('%Y-%m-%d %H:%M')} to {end_dt_utc.strftime('%Y-%m-%d %H:%M')} UTC")

    tasks = {
        'ware_obs': lambda: fetch_nwps_wrvv2_observed(),
        'ware_fcst': lambda: fetch_nwps_wrvv2_forecast(),
        'yt_winds': lambda: fetch_coops_product("8637689", "wind", begin_dt_utc, end_dt_utc),
        'yt_press': lambda: fetch_coops_product("8637689", "air_pressure", begin_dt_utc, end_dt_utc),
        'yt_temps': lambda: fetch_coops_product("8637689", "air_temperature", begin_dt_utc, end_dt_utc),
        'yt_water': lambda: fetch_coops_product("8637689", "water_level", begin_dt_utc, end_dt_utc),
        'yt_preds_past': lambda: fetch_coops_product("8637689", "predictions", begin_dt_utc, end_dt_utc),
        'yt_preds_future': lambda: fetch_coops_product("8637689", "predictions", now_utc, forward_end_utc),
        'wm_water': lambda: fetch_coops_product("8636580", "water_level", begin_dt_utc, end_dt_utc),
        'wm_preds_past': lambda: fetch_coops_product("8636580", "predictions", begin_dt_utc, end_dt_utc),
        'wm_preds_future': lambda: fetch_coops_product("8636580", "predictions", now_utc, forward_end_utc),
        'sw_water': lambda: fetch_coops_product("8638610", "water_level", begin_dt_utc, end_dt_utc),
        'sw_preds_past': lambda: fetch_coops_product("8638610", "predictions", begin_dt_utc, end_dt_utc),
        'sw_preds_future': lambda: fetch_coops_product("8638610", "predictions", now_utc, forward_end_utc),
        'fort_obs': lambda: fetch_fort_monroe_observed(),
        'nws_fcst': lambda: fetch_nws_hourly_forecast(),
        'qpf_map': lambda: fetch_nws_qpf_map(),
    }

    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        future_to_key = {executor.submit(func): key for key, func in tasks.items()}
        for future in concurrent.futures.as_completed(future_to_key):
            key = future_to_key[future]
            try:
                results[key] = future.result()
            except Exception as ex:
                log(f"[WARN] Error fetching {key}: {ex}")
                results[key] = [] if key != 'qpf_map' else {}

    ware_obs = results.get('ware_obs', [])
    ware_fcst = results.get('ware_fcst', [])
    yt_winds = results.get('yt_winds', [])
    yt_press = results.get('yt_press', [])
    yt_temps = results.get('yt_temps', [])
    yt_water = results.get('yt_water', [])
    yt_preds_past = results.get('yt_preds_past', [])
    yt_preds_future = results.get('yt_preds_future', [])
    wm_water = results.get('wm_water', [])
    wm_preds_past = results.get('wm_preds_past', [])
    wm_preds_future = results.get('wm_preds_future', [])
    sw_water = results.get('sw_water', [])
    sw_preds_past = results.get('sw_preds_past', [])
    sw_preds_future = results.get('sw_preds_future', [])
    fort_obs = results.get('fort_obs', [])
    nws_fcst = results.get('nws_fcst', [])
    qpf_map = results.get('qpf_map', {})

    log(f"      -> Ware River obs: {len(ware_obs)}, fcst: {len(ware_fcst)}")
    log(f"      -> Yorktown winds: {len(yt_winds)}, baro: {len(yt_press)}, water: {len(yt_water)}, fwd tides: {len(yt_preds_future)}")
    log(f"      -> Windmill Pt water: {len(wm_water)}, verified: {len(wm_preds_past)}, fwd tides: {len(wm_preds_future)}")
    log(f"      -> Sewells Pt water: {len(sw_water)}, verified: {len(sw_preds_past)}, fwd tides: {len(sw_preds_future)}")
    log(f"      -> Fort Monroe sensor: {len(fort_obs)} observations")
    log(f"      -> NWS AKQ forecast: {len(nws_fcst)} intervals, QPF: {len(qpf_map)} intervals")

    # Data processing & alignment
    log("\n[*] Resampling & aligning recent observations on hourly timestamps...")
    hourly_obs = aggregate_hourly_observations(
        ware_obs, yt_winds, yt_press, yt_temps, yt_water, yt_preds_past,
        wm_water, wm_preds_past, sw_water, sw_preds_past, lookback_hours=args.hours
    )
    add_fort_hourly(hourly_obs, fort_obs)
    log(f"    -> Aligned {len(hourly_obs)} hourly observation rows.")

    log("[*] Building forward 48-hour Hybrid Hydrodynamic–ML forecast timeline...")
    fcst_timeline = build_forecast_timeline(
        ware_fcst, nws_fcst, yt_preds_future, wm_preds_future, qpf_map,
        sewells_pred_fcst=sw_preds_future, max_hours=48
    )
    log(f"    -> Built {len(fcst_timeline)} hourly forecast periods.")

    # Status summary
    status_summary = generate_latest_status(
        ware_obs=ware_obs,
        yt_winds=yt_winds,
        yt_press=yt_press,
        yt_temps=yt_temps,
        yt_water=yt_water,
        yt_preds=yt_preds_past,
        wm_water=wm_water,
        wm_preds=wm_preds_past,
        sw_water=sw_water,
        sw_preds=sw_preds_past,
        nwps_fcst=ware_fcst,
        fcst_timeline=fcst_timeline,
    )

    status_summary["official_nws_alerts"] = fetch_official_alerts()
    status_summary["source_health"] = SOURCE_HEALTH.copy()
    latest_fort = fort_obs[-1] if fort_obs else {}
    ft = latest_fort.get("datetime_utc")
    status_summary["forecast_issued_at_utc"] = FORECAST_ISSUED_AT
    status_summary["fort_monroe"] = {
        "station": "FTMV2 / USGS 0204289994", "role": "evaluation_only",
        "observation_time_utc": ft.isoformat() if ft else None,
        "received_at_utc": latest_fort.get("received_at_utc"),
        "elevation_navd88_ft": latest_fort.get("elevation_navd88_ft"),
        "water_level_mllw_ft": latest_fort.get("water_level_mllw_ft"),
        "datum_offset_ft": -1.70, "fresh": is_recent(ft.isoformat()) if ft else False,
        "model_promoted": False,
    }
    try:
        status_summary["live_verification"] = archive_and_verify(status_summary, ware_obs)
    except Exception as ex:
        # Verification is advisory: it must never abort ingest, dashboard, or alerts.
        log(f"[WARN] Forecast verification failed ({ex}); continuing without updated scores.")
        status_summary["live_verification"] = {"error": str(ex)[:200], "degraded": True}

    # Write files
    log(f"\n[*] Writing outputs:")
    
    preserve_last_forecast(status_summary, args.json_out)
    atomic_write_json(args.json_out, status_summary)
    log(f"    -> Status JSON: {args.json_out}")

    if hourly_obs:
        write_csv(args.obs_csv_out, hourly_obs, list(hourly_obs[0].keys()))
        log(f"    -> Recent Observations CSV: {args.obs_csv_out} ({len(hourly_obs)} rows)")
        
        if args.archive_csv_out:
            added_cnt, total_archived = update_archive_observations(args.archive_csv_out, hourly_obs)
            log(f"    -> Cumulative Archive CSV  : {args.archive_csv_out} (+{added_cnt} new hours, total: {total_archived} rows)")

    if fcst_timeline:
        write_csv(args.fcst_csv_out, fcst_timeline, list(fcst_timeline[0].keys()))
        log(f"    -> Forecast CSV: {args.fcst_csv_out} ({len(fcst_timeline)} rows)")

    # Terminal summary display
    curr = status_summary["current_conditions"]
    outl = status_summary["forecast_48h_outlook"]
    log("\n" + "=" * 72)
    log(f"CURRENT STATUS ({curr['observation_timestamp_local']}):")
    log(f"  Ware River Stage : {curr['ware_river_stage_mllw_ft']} ft MLLW ({curr['ware_river_stage_navd88_ft']} ft NAVD88)")
    log(f"  Ground Inundation: {curr['estimated_local_flood_depth_in']} inches ({curr['flood_risk_label']})")
    log(f"  Vehicle Access   : {curr['vehicle_passability']}")
    log(f"  Yorktown Wind    : {curr['yorktown_wind_speed_mph']} mph from {curr['yorktown_wind_dir_cardinal']} ({curr['yorktown_wind_dir_deg']}°)")
    log(f"  Wind Vectors     : Along-Bay={curr['along_bay_wind_vector_mph']} mph, Cross-Bay={curr['cross_bay_wind_vector_mph']} mph")
    wm_surge_val = curr.get("windmill_point_storm_surge_residual_ft")
    wm_surge_str = f"{wm_surge_val:+.2f}" if wm_surge_val is not None else "N/A"
    sw_surge_val = curr.get("sewells_point_storm_surge_residual_ft")
    sw_surge_str = f"{sw_surge_val:+.2f}" if sw_surge_val is not None else "N/A"
    log(f"  Baro Pressure    : {curr.get('yorktown_baro_pressure_mb', 'N/A')} mb | Windmill Surge: {wm_surge_str} ft | Sewells Surge: {sw_surge_str} ft")
    grad_val = curr.get("bay_hydraulic_gradient_ft")
    grad_str = f"{grad_val:+.2f}" if grad_val is not None else "N/A"
    slope_val = curr.get("bay_hydraulic_slope_ft_per_mile")
    slope_str = f"{slope_val}" if slope_val is not None else "N/A"
    log(f"  Bay Hydraulic Grad: {grad_str} ft ({slope_str} ft/mi) -> {curr.get('bay_hydraulic_pressure_direction', 'N/A')}")
    log("-" * 72)
    log("MICRO-TOPOGRAPHY SECTOR STATUS:")
    for k, v in curr["site_sectors"].items():
        depth_val = v.get("depth_in")
        depth_str = f"{depth_val:>4.1f}\"" if depth_val is not None else " N/A "
        log(f"  • {v['name']:<36}: {depth_str} [{v['status']}]")
    log("-" * 72)
    log("48-HOUR HAZARD OUTLOOK:")
    log(f"  Peak Hybrid Stage: {outl['peak_forecast_stage_mllw_ft']} ft at {outl['peak_forecast_stage_time_local']}")
    log(f"  Peak Flood Depth : {outl['peak_estimated_flood_depth_in']} inches ({outl['peak_risk_label']})")
    log(f"  Peak Passability : {outl['peak_vehicle_passability']}")
    log(f"  Hours >= 4.0 ft  : {outl['hours_at_or_above_action_stage']} hours")
    log(f"  Advisory         : {outl['advisory_summary']}")
    log("=" * 72)

if __name__ == "__main__":
    main()
