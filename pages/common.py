"""Shared helpers for the page builders. Split out of generate_dashboard.py unchanged (refactor step 1)."""
import os
import json
import csv
import math
import argparse
import copy
import html
import hashlib
import base64
import re
from functools import wraps
from runtime_safety import assess_status, finite_number
from datetime import datetime

# Global topic configuration
DEFAULT_NTFY_TOPIC = os.getenv("NTFY_TOPIC", "mathews-flood-23128")
NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
from urllib.parse import urlsplit
_url = urlsplit(NTFY_SERVER)
if (_url.scheme != "https" or not _url.hostname or _url.username or _url.password
        or _url.path or _url.query or _url.fragment or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", DEFAULT_NTFY_TOPIC)):
    raise ValueError("Invalid public ntfy server/topic configuration")


import resident_ui

class HtmlText(str):
    """Keep raw strings in JSON and escape interpolation into HTML."""
    def __format__(self, spec):
        return html.escape(super().__format__(spec), quote=True)
    def replace(self, *args):
        return HtmlText(super().replace(*args))
    def strip(self, *args):
        return HtmlText(super().strip(*args))
    def split(self, *args):
        return [HtmlText(v) for v in super().split(*args)]
    def __add__(self, other):
        return HtmlText(super().__add__(other))


def display_value(value):
    return "Unknown" if value is None else value


def escape_view(value):
    if isinstance(value, str):
        return HtmlText(value)
    if isinstance(value, list):
        return [escape_view(v) for v in value]
    if isinstance(value, dict):
        return {escape_view(k): escape_view(v) for k, v in value.items()}
    return value


def status_for_display(status):
    status = copy.deepcopy(status)
    quality = assess_status(status)
    if status.get("display_only_fallback"):
        quality.update(forecast_available=False, forecast_usable=False, alerts_all_clear_allowed=False, state="degraded")
    status["data_quality"] = quality
    fallback = status.get("last_available_forecast", {})
    if not any(finite_number(row.get("forecast_stage_mllw_ft")) for row in status.get("forecast_hourly_timeline", [])) and fallback:
        status["forecast_hourly_timeline"] = fallback.get("forecast_hourly_timeline", [])
        status["forecast_48h_outlook"] = fallback.get("forecast_48h_outlook", {})
        status["display_forecast_saved_at_utc"] = fallback.get("saved_at_utc")
        status["display_forecast_issued_at_utc"] = fallback.get("forecast_issued_at_utc")
        status["display_only_fallback"] = True
    if not quality["current_available"]:
        import micro_topography
        curr = status.setdefault("current_conditions", {})
        unknown = micro_topography.evaluate_compound_inundation(None)
        status["last_available_current_conditions"] = copy.deepcopy(curr)
        curr.update(flood_risk_tier=-1, flood_risk_label="Unknown (gauge missing or stale)",
                    vehicle_passability_code="UNKNOWN", vehicle_passability=unknown["vehicle_passability_label"],
                    vehicle_passability_desc=unknown["vehicle_passability_desc"])
        if not finite_number(curr.get("ware_river_stage_mllw_ft")):
            curr.update(estimated_local_flood_depth_in=None, site_sectors=unknown["sectors"], community_streets=unknown["streets"])
    if not quality["forecast_available"]:
        outl = status.setdefault("forecast_48h_outlook", {})
        if outl.get("peak_risk_tier", -1) <= 0:
            outl["peak_risk_tier"] = -1
        outl["advisory_summary"] = "Forecast incomplete or stale. Flooding cannot be ruled out."
    return status


def safe_template(function):
    @wraps(function)
    def render(status, *args, **kwargs):
        document = function(escape_view(status_for_display(status)),
                            *(escape_view(a) for a in args), **{k: escape_view(v) for k, v in kwargs.items()})
        if not document.startswith("<!DOCTYPE"):
            return document
        # New HTML must never load an old age guard from the browser/CDN cache.
        # The worker caches these exact URLs for offline use after an online visit.
        from pathlib import Path
        for asset in ('assets/community.js', 'assets/community.css'):
            asset_path = Path(__file__).resolve().parent.parent / asset  # repo root (this module lives in pages/)
            if not asset_path.is_file():
                continue  # The publication allowlist enforces assets at deploy time.
            revision = hashlib.sha256(asset_path.read_bytes()).hexdigest()[:12]
            document = document.replace('"' + asset + '"', '"' + asset + '?v=' + revision + '"')
        document = document.replace('</head>', '<link rel="manifest" href="manifest.webmanifest"><meta name="theme-color" content="#0f172a"></head>', 1)
        scripts = re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', document, re.S)
        handlers = [html.unescape(value) for value in re.findall(r'on(?:click|input|change)="([^"]*)"', document)]
        hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode() + "'" for text in scripts + handlers]
        policy = ("default-src 'self'; script-src 'self' 'unsafe-hashes' " + " ".join(hashes)
                  + "; style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://unpkg.com https://fonts.googleapis.com; "
                  + "font-src 'self' https://cdnjs.cloudflare.com https://fonts.gstatic.com; "
                  + "img-src 'self' data: https://tile.openstreetmap.org https://server.arcgisonline.com https://api.qrserver.com https://unpkg.com; "
                  + "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'")
        return document.replace('<meta charset="UTF-8">', '<meta charset="UTF-8">\n  <meta http-equiv="Content-Security-Policy" content="' + html.escape(policy, quote=True) + '">', 1)
    return render


# Common color themes & risk tiers
TIER_STYLES = {
    -1: {"badge_bg": "bg-slate-100", "badge_text": "text-slate-800", "badge_border": "border-slate-400",
         "pill": "bg-slate-500", "banner_bg": "bg-slate-100", "banner_border": "border-slate-400",
         "banner_text": "text-slate-950", "banner_sub": "text-slate-800", "accent": "#64748b",
         "icon": "fa-circle-question", "label": "Unknown (data unavailable)"},
    0: {
        "badge_bg": "bg-emerald-100",
        "badge_text": "text-emerald-800",
        "badge_border": "border-emerald-300",
        "pill": "bg-emerald-500",
        "banner_bg": "bg-emerald-50",
        "banner_border": "border-emerald-300",
        "banner_text": "text-emerald-950",
        "banner_sub": "text-emerald-800",
        "accent": "#10b981",
        "icon": "fa-circle-check",
        "label": "Tier 0 (Normal / Safe)"
    },
    1: {
        "badge_bg": "bg-amber-100",
        "badge_text": "text-amber-800",
        "badge_border": "border-amber-300",
        "pill": "bg-amber-500",
        "banner_bg": "bg-amber-50",
        "banner_border": "border-amber-300",
        "banner_text": "text-amber-950",
        "banner_sub": "text-amber-800",
        "accent": "#f59e0b",
        "icon": "fa-triangle-exclamation",
        "label": "Tier 1 (Nuisance / Ditch Full)"
    },
    2: {
        "badge_bg": "bg-orange-100",
        "badge_text": "text-orange-800",
        "badge_border": "border-orange-300",
        "pill": "bg-orange-500",
        "banner_bg": "bg-orange-50",
        "banner_border": "border-orange-300",
        "banner_text": "text-orange-950",
        "banner_sub": "text-orange-800",
        "accent": "#ea580c",
        "icon": "fa-car-burst",
        "label": "Tier 2 (Moderate / Driveway Blocked)"
    },
    3: {
        "badge_bg": "bg-red-100",
        "badge_text": "text-red-800",
        "badge_border": "border-red-300",
        "pill": "bg-red-500",
        "banner_bg": "bg-red-50",
        "banner_border": "border-red-300",
        "banner_text": "text-red-950",
        "banner_sub": "text-red-800",
        "accent": "#dc2626",
        "icon": "fa-triangle-exclamation",
        "label": "Tier 3 (Severe / Property Submerged)"
    }
}

def build_shared_navbar(active_page, status):
    return resident_ui.navbar(active_page, status)

@safe_template
def build_shared_footer(status):
    return resident_ui.footer(status)
