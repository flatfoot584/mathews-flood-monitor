#!/usr/bin/env python3
"""
micro_topography.py — Property Elevation Profile & Compound Pluvial Inundation Engine
for Mathews County, Virginia Coastal Flood Prediction System.

Site facts (inverts, datum offset, depth coefficients, calibration status) are data: zones/<name>.json.

Implements:
1. Multi-sector micro-topographical elevation mapping (MLLW and NAVD88)
2. Compound pluvial (rainfall) + tidal backwater physics
3. Sector-by-sector inundation status (Ditches, Driveway Apron, Main Driveway, Yard, Garage)
4. Granular vehicle passability assessment (Sedans vs. SUVs/Trucks vs. Emergency)

Author: Antigravity Assistant for Mathews County Flood Prediction Project
"""

import math  # noqa: F401  (kept: callers may use micro_topography.math)
from runtime_safety import finite_number
from zones import default_zone

# Site facts live in zones/blackwater.json (refactor: zone data model, Phase 1). The module-level names
# below are kept so existing importers and tests keep working; they point at the default zone's data.
ZONE = default_zone()

# Primary ground-truth observation benchmark coordinates (Daniel Ave, Blackwater, Mathews County, VA)
BENCHMARK_LAT = ZONE.benchmark_lat
BENCHMARK_LON = ZONE.benchmark_lon
BENCHMARK_LOCATION = ZONE.benchmark_location

DATUM_OFFSET_NAVD88_MLLW = ZONE.datum_offset_navd88_minus_mllw_ft  # NAVD88 = MLLW - 1.64 ft (Ware River gauge)
FLOOD_STAGE_THRESHOLD = ZONE.flood_stage_threshold_ft              # ft MLLW (ditch bank full)

COMMUNITY_NAME = ZONE.community_name

# Community street network profiles anchored to USGS 3DEP 1-meter LiDAR:
# Invert elevations indicate the lowest dip where tidal backwater begins accumulating.
COMMUNITY_STREET_PROFILES = ZONE.streets

# Property elevation sectors anchored to USGS 3DEP 1-meter LiDAR at 37.420183, -76.406550:
# - Ditch culvert invert: 2.41' NAVD88 (4.05' MLLW)
# - Main driveway benchmark: 2.76' NAVD88 (4.40' MLLW)
# - Residence / garage pad: 3.26' NAVD88 (4.90' MLLW)
SECTOR_PROFILES = ZONE.sectors


def calculate_backwater_restriction(stage_mllw_ft, zone=None):
    """
    Calculate drainage ditch backwater blockage factor (0.0 = full gravity drain, 1.0 = completely blocked).
    Gravity flow slows as stage passes the zone's onset (3.80 ft here), reaching complete restriction at its
    full-restriction stage (4.20 ft).
    """
    zone = zone or ZONE
    if stage_mllw_ft is None:
        return 0.0
    if stage_mllw_ft <= zone.backwater_onset_ft:
        return 0.0
    elif stage_mllw_ft >= zone.backwater_full_ft:
        return 1.0
    else:
        return (stage_mllw_ft - zone.backwater_onset_ft) / (zone.backwater_full_ft - zone.backwater_onset_ft)


def _sectors_without_depth(zone, status, extra=None):
    return {key: {**sec, "invert_navd88_ft": round(sec["invert_mllw_ft"] + zone.datum_offset_navd88_minus_mllw_ft, 2),
                  "depth_in": None, "status": status, "is_submerged": None, **(extra or {})}
            for key, sec in zone.sectors.items()}


def _unavailable_result(zone, rain_rolling_6h_in):
    return {
        "community_name": zone.community_name, "stage_mllw_ft": None, "stage_navd88_ft": None,
        "rainfall_6h_in": rain_rolling_6h_in, "backwater_restriction_pct": None,
        "tidal_depth_in": None, "pluvial_trapped_depth_in": None, "total_compound_depth_in": None,
        "vehicle_passability_code": "UNKNOWN", "vehicle_passability_label": "UNKNOWN — DATA UNAVAILABLE",
        "vehicle_passability_desc": "Water-level data unavailable. Do not infer that roads are dry.",
        "sectors": _sectors_without_depth(zone, "UNKNOWN"),
        "streets": {key: {**sec, "name": key, "depth_in": None, "status": "UNKNOWN", "code": "UNKNOWN"}
                    for key, sec in zone.streets.items()},
    }


def _screening_result(zone, stage_mllw_ft, rain_rolling_6h_in):
    """Uncalibrated zone: terrain-only 'likely affected' flags, and never a depth."""
    def flag(invert):
        return stage_mllw_ft >= invert
    return {
        "community_name": zone.community_name, "calibration_status": zone.calibration_status,
        "stage_mllw_ft": round(stage_mllw_ft, 2),
        "stage_navd88_ft": round(stage_mllw_ft + zone.datum_offset_navd88_minus_mllw_ft, 2),
        "rainfall_6h_in": round(float(rain_rolling_6h_in or 0.0), 2), "backwater_restriction_pct": None,
        "tidal_depth_in": None, "pluvial_trapped_depth_in": None, "total_compound_depth_in": None,
        "vehicle_passability_code": "SCREENING", "vehicle_passability_label": "TERRAIN SCREENING ONLY — NO DEPTH ESTIMATE",
        "vehicle_passability_desc": "This area has not been calibrated against observed flooding. Streets marked likely affected "
                                    "may have water; depth is not estimated. Do not infer that unmarked roads are dry.",
        "sectors": _sectors_without_depth(zone, "SCREENING", None),
        "streets": {name: {**info, "name": name, "depth_in": None, "code": "SCREENING",
                           "status": "LIKELY AFFECTED" if flag(info["invert_mllw_ft"]) else "SCREENING — NOT CALIBRATED",
                           "likely_affected": flag(info["invert_mllw_ft"])}
                    for name, info in zone.streets.items()},
    }


def evaluate_compound_inundation(stage_mllw_ft, rain_rolling_6h_in=0.0, zone=None):
    """
    Compute compound tidal + pluvial inundation and evaluate each property sector.

    Args:
        stage_mllw_ft: Ware River gauge stage in feet MLLW
        rain_rolling_6h_in: Cumulative 6-hour rainfall in inches
        zone: zones.Zone to evaluate (default: the Blackwater zone)

    Returns:
        Structured dict with total flood depth, compound pluvial addition,
        sector-specific status, and vehicular accessibility matrix.
    """
    zone = zone or ZONE
    if not finite_number(stage_mllw_ft):
        return _unavailable_result(zone, rain_rolling_6h_in)
    if not zone.calibrated:
        return _screening_result(zone, stage_mllw_ft, rain_rolling_6h_in)

    # 1. Base tidal flood depth on property reference marker
    # Regression (zones/*.json): depth = slope * stage + intercept; Blackwater: 12.0 * stage - 48.52
    if stage_mllw_ft >= zone.flood_stage_threshold_ft:
        # Clamped at zero: the fitted onset can sit above the flood-stage gate (3.99 ft gate, ~4.04 ft onset).
        tidal_depth_in = round(max(0.0, zone.benchmark_slope_in_per_ft * stage_mllw_ft + zone.benchmark_intercept_in), 2)
    else:
        tidal_depth_in = 0.0

    # 2. Compound pluvial backwater trapped depth
    backwater_factor = calculate_backwater_restriction(stage_mllw_ft, zone)
    # Rainfall trapped on flat ground with 1.4x micro-swale concentration
    pluvial_trapped_in = round(float(rain_rolling_6h_in or 0.0) * backwater_factor * zone.pluvial_concentration, 2)
    total_depth_in = round(max(0.0, tidal_depth_in + pluvial_trapped_in), 2)

    # 3. Micro-topography sectors
    sector_results = {}
    for key, sec in zone.sectors.items():
        inv = sec["invert_mllw_ft"]
        inv_navd = round(inv + zone.datum_offset_navd88_minus_mllw_ft, 2)
        ponding_status = zone.sector_behavior[key]["pluvial_ponding_status"]

        if stage_mllw_ft < inv:
            if pluvial_trapped_in > 0 and ponding_status is not None:
                sec_depth = pluvial_trapped_in
                status = ponding_status
            else:
                sec_depth = 0.0
                status = "No tidal flooding estimated"
        else:
            rise_ft = stage_mllw_ft - inv
            # Stage rise converted to ground depth inches (~11.0 to 11.5 in per ft rise)
            base_in = rise_ft * zone.surface_depth_slope_in_per_ft
            sec_depth = round(base_in + pluvial_trapped_in, 1)
            status = "SUBMERGED"

        sector_results[key] = {
            "name": sec["name"],
            "invert_mllw_ft": inv,
            "invert_navd88_ft": inv_navd,
            "depth_in": sec_depth,
            "status": status,
            "is_submerged": sec_depth > 0.0
        }

    # 4. Community street network assessment
    yellow_below, orange_below = zone.yellow_below_in, zone.orange_below_in
    street_results = {}
    for st_name, st_info in zone.streets.items():
        st_inv = st_info["invert_mllw_ft"]
        if stage_mllw_ft < st_inv:
            st_depth = pluvial_trapped_in
            st_status = "No tidal flooding estimated" if st_depth == 0 else f"Rain Ponding ({st_depth}\")"
            st_code = "GREEN" if st_depth == 0 else "YELLOW" if st_depth < yellow_below else "ORANGE" if st_depth < orange_below else "RED"
        else:
            st_rise = stage_mllw_ft - st_inv
            st_depth = round(st_rise * zone.surface_depth_slope_in_per_ft + pluvial_trapped_in, 1)
            if st_depth < yellow_below:
                st_status = f"Puddles & Ditch Full ({st_depth}\")"
                st_code = "YELLOW"
            elif st_depth < orange_below:
                st_status = f"Flooding estimated ({st_depth}\")"
                st_code = "ORANGE"
            else:
                st_status = f"Impassable Deep Water ({st_depth}\")"
                st_code = "RED"
        street_results[st_name] = {
            "name": st_name,
            "invert_mllw_ft": st_inv,
            "invert_navd88_ft": st_info["invert_navd88_ft"],
            "depth_in": st_depth,
            "status": st_status,
            "code": st_code,
            "description": st_info["description"]
        }

    # 5. Vehicle passability assessment: the deepest water on any access route (route sectors + streets)
    route_depths = [sector_results[key]["depth_in"] for key in zone.route_sector_keys]
    route_depth = max(*route_depths, *(st["depth_in"] for st in street_results.values()))
    if route_depth == 0.0:
        passability_code = "GREEN"
        passability_label = "NO INUNDATION ESTIMATED"
        passability_desc = "No modeled standing water on community streets or driveway. Check actual conditions before travel."
    elif route_depth < yellow_below:
        passability_code = "YELLOW"
        passability_label = "LOW-SPOT FLOODING ESTIMATED"
        passability_desc = "Standing water on an access route. Avoid flooded roads; depth and road condition may differ from estimates."
    elif route_depth < orange_below:
        passability_code = "ORANGE"
        passability_label = "FLOODED ACCESS ROUTES — DO NOT DRIVE"
        passability_desc = "Access routes have modeled flooding. Do not drive into standing water. Move vehicles before flooding begins."
    else:
        passability_code = "RED"
        passability_label = "DEEP FLOODING ESTIMATED — DO NOT ENTER"
        passability_desc = "Deep modeled water on an access route. Do not enter flooded roads, regardless of vehicle clearance."

    return {
        "community_name": zone.community_name,
        "stage_mllw_ft": round(stage_mllw_ft, 2),
        "stage_navd88_ft": round(stage_mllw_ft + zone.datum_offset_navd88_minus_mllw_ft, 2),
        "rainfall_6h_in": round(float(rain_rolling_6h_in or 0.0), 2),
        "backwater_restriction_pct": round(backwater_factor * 100, 1),
        "tidal_depth_in": tidal_depth_in,
        "pluvial_trapped_depth_in": pluvial_trapped_in,
        "total_compound_depth_in": total_depth_in,
        "vehicle_passability_code": passability_code,
        "vehicle_passability_label": passability_label,
        "vehicle_passability_desc": passability_desc,
        "sectors": sector_results,
        "streets": street_results
    }

if __name__ == "__main__":
    import sys
    test_stage = float(sys.argv[1]) if len(sys.argv) > 1 else 4.45
    test_rain = float(sys.argv[2]) if len(sys.argv) > 2 else 1.5
    res = evaluate_compound_inundation(test_stage, test_rain)
    print("=" * 60)
    print(f"STAGE: {res['stage_mllw_ft']} ft MLLW | RAIN (6h): {res['rainfall_6h_in']} in")
    print(f"Total Depth: {res['total_compound_depth_in']}\" (Tidal: {res['tidal_depth_in']}\", Rain trapped: {res['pluvial_trapped_depth_in']}\")")
    print(f"Passability: {res['vehicle_passability_label']} ({res['vehicle_passability_desc']})")
    print("-" * 60)
    for k, v in res['sectors'].items():
        print(f"  • {v['name']:<38}: {v['depth_in']:>4.1f}\" [{v['status']}]")
    print("=" * 60)
