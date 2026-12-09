"""Physical constants and pure risk/depth math for the Blackwater site (moved unchanged from ingest_realtime)."""
from runtime_safety import UNKNOWN_TIER
from zoneinfo import ZoneInfo
from runtime_safety import finite_number
from zones import default_zone



# Site coefficients come from the zone file (zones/blackwater.json): one source of truth, shared with micro_topography.
_ZONE = default_zone()

EASTERN_TZ = ZoneInfo("America/New_York")
FLOOD_STAGE_THRESHOLD = _ZONE.flood_stage_threshold_ft  # ft (approx 4.0 ft)
STAGE_TO_DEPTH_SLOPE = _ZONE.benchmark_slope_in_per_ft  # inches per foot rise
STAGE_TO_DEPTH_INTERCEPT = _ZONE.benchmark_intercept_in
DATUM_OFFSET_NAVD88_MLLW = _ZONE.datum_offset_navd88_minus_mllw_ft  # NAVD88 = MLLW - 1.64 ft (Ware River gauge)
COMPASS_DIRS = {
    'N': 0.0, 'NNE': 22.5, 'NE': 45.0, 'ENE': 67.5,
    'E': 90.0, 'ESE': 112.5, 'SE': 135.0, 'SSE': 157.5,
    'S': 180.0, 'SSW': 202.5, 'SW': 225.0, 'WSW': 247.5,
    'W': 270.0, 'WNW': 292.5, 'NW': 315.0, 'NNW': 337.5
}


def degrees_to_compass(deg):
    if deg is None:
        return "N/A"
    deg = deg % 360
    val = int((deg / 22.5) + 0.5)
    arr = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
           "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    return arr[val % 16]


def get_risk_tier(stage_mllw_ft):
    if not finite_number(stage_mllw_ft):
        return UNKNOWN_TIER, "Unknown (water-level data unavailable)"
    if stage_mllw_ft < 4.0:
        return 0, "Tier 0 (Normal / Safe)"
    elif stage_mllw_ft < 4.4:
        return 1, "Tier 1 (Nuisance / Ditch Full)"
    elif stage_mllw_ft < 4.8:
        return 2, "Tier 2 (Moderate Inundation)"
    else:
        return 3, "Tier 3 (Severe Inundation)"


def estimate_flood_depth_in(stage_mllw_ft):
    if not finite_number(stage_mllw_ft):
        return None
    if stage_mllw_ft < FLOOD_STAGE_THRESHOLD:
        return 0.0
    depth = STAGE_TO_DEPTH_SLOPE * stage_mllw_ft + STAGE_TO_DEPTH_INTERCEPT
    return max(0.0, round(depth, 2))
