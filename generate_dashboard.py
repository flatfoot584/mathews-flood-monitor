#!/usr/bin/env python3
"""
generate_dashboard.py — Multi-Page Coastal Flood Monitoring & Educational Portal
for Mathews County, Virginia Flood Prediction System.

Generates a complete, modern, human-friendly multi-page web portal:
1. index.html (& flood_dashboard.html): Live Monitor with Human Impact Advisory, Interactive Leaflet Flood Map,
   Property Elevation Cross-Section, Vehicle Passability Matrix, and 48-Hour Hydrograph.
2. alerts.html (& subscribe.html): Instant Mobile Alerts & Step-by-Step Setup Guide with QR code,
   push notification timelines, and privacy-first ntfy.sh integration.
3. about.html: The Project History and Public Observation Summary (2021-2026),
   Discovery of the 3.99 ft Threshold, and Compound Pluvial Physics.
4. guide.html: Visual Flood Severity Tiers (Tier 0 to Tier 3), Vehicle Water Depth Safety Guide,
   and Plain-English Coastal Definitions (MLLW vs NAVD88, Storm Surge Residual, Wind Set-Up).
5. data.html: Major Storm Comparison (Erin, Oct 2025 Record Flood, Sep 2026 Nor'easters, Helene, Ian),
   Yearly Aggregated Observer Dataset Explorer, and Direct Data Downloads.

Author: Antigravity Assistant for Mathews County Flood Prediction Project
"""

import seo
import argparse
import csv
import json
import os
# Public names re-exported so existing imports (tests, CLI) keep working.
import html  # noqa: F401
import resident_ui  # noqa: F401
from pages.common import DEFAULT_NTFY_TOPIC, HtmlText, NTFY_SERVER, TIER_STYLES, build_shared_footer, build_shared_navbar, display_value, escape_view, safe_template, status_for_display  # noqa: F401
from pages.index import build_index_html
from pages.alerts import build_alerts_html, build_subscribe_redirect
from pages.about import build_about_html
from pages.guide import build_guide_html
from pages.data import build_data_html
from pages.science import build_science_html
from pages.pilot import build_pilot_html


def load_data(status_json_path, obs_csv_path, fcst_csv_path, ground_truth_path):
    with open(status_json_path, "r", encoding="utf-8") as f:
        status = json.load(f)

    obs_rows = []
    if os.path.exists(obs_csv_path):
        with open(obs_csv_path, "r", encoding="utf-8") as f:
            obs_rows = list(csv.DictReader(f))

    fcst_rows = []
    if os.path.exists(fcst_csv_path):
        with open(fcst_csv_path, "r", encoding="utf-8") as f:
            fcst_rows = list(csv.DictReader(f))

    ground_truth_rows = []
    if os.path.exists(ground_truth_path):
        with open(ground_truth_path, "r", encoding="utf-8") as f:
            ground_truth_rows = list(csv.DictReader(f))

    return status, obs_rows, fcst_rows, ground_truth_rows

# ==============================================================================
# MAIN DRIVER FUNCTION
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(description="Generate comprehensive multi-page coastal flood portal.")
    parser.add_argument("--status-json", default="latest_status.json", help="Path to latest status JSON")
    parser.add_argument("--obs-csv", default="realtime_recent_observations.csv", help="Path to observations CSV")
    parser.add_argument("--fcst-csv", default="forecast_48h.csv", help="Path to forecast CSV")
    parser.add_argument("--ground-truth", default="observer_yearly_summary.csv", help="Path to public yearly aggregate CSV")
    args = parser.parse_args()

    status, obs_rows, fcst_rows, ground_truth_rows = load_data(
        args.status_json, args.obs_csv, args.fcst_csv, args.ground_truth
    )

    # 1. Build index.html & flood_dashboard.html
    index_html = build_index_html(status, obs_rows, fcst_rows)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(index_html, "index.html"))
    with open("flood_dashboard.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(index_html, "flood_dashboard.html"))
    print("[+] Generated: index.html & flood_dashboard.html (Live Monitor & Interactive Map)")

    # 2. Build alerts.html & subscribe.html (subscribe redirects to alerts)
    alerts_html = build_alerts_html(status)
    with open("alerts.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(alerts_html, "alerts.html"))
    with open("subscribe.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(build_subscribe_redirect(), "subscribe.html"))
    print("[+] Generated: alerts.html (dedicated mobile alerts guide) & subscribe.html (redirect)")

    # 3. Build about.html
    about_html = build_about_html(status)
    with open("about.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(about_html, "about.html"))
    print("[+] Generated: about.html (The Story, Public History & Physical Breakthroughs)")

    # 4. Build guide.html
    guide_html = build_guide_html(status)
    with open("guide.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(guide_html, "guide.html"))
    print("[+] Generated: guide.html (4 Flood Severity Tiers, Vehicle Safety & Plain-English Glossary)")

    # 5. Build data.html
    data_html = build_data_html(status, ground_truth_rows, obs_rows)
    with open("data.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(data_html, "data.html"))
    print("[+] Generated: data.html (Historical Storm Comparisons & Public Data Downloads)")

    # 6. Build science.html
    evidence_path = os.path.join("models", "scientific_evidence.json")
    evidence = {}
    if os.path.exists(evidence_path):
        with open(evidence_path, "r", encoding="utf-8") as f:
            evidence = json.load(f)

    science_html = build_science_html(status, evidence)
    with open("science.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(science_html, "science.html"))
    print("[+] Generated: science.html (Scientific Methodology, Empirical Benchmarks & Changelog)")

    # 7. Exploratory Gwynn's Island screening page. Optional input: without pilot data the page says "unavailable".
    pilot = None
    pilot_path = "pilot_gwynns_island.json"
    if os.path.exists(pilot_path):
        try:
            with open(pilot_path, "r", encoding="utf-8") as f:
                pilot = json.load(f)
        except (OSError, ValueError):
            pilot = None
    geometry_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zones", "gwynns-island.geometry.json")
    with open(geometry_path, "r", encoding="utf-8") as f:
        pilot_geometry = json.load(f)
    with open("gwynns_island.html", "w", encoding="utf-8") as f:
        f.write(seo.inject(build_pilot_html(pilot, pilot_geometry), "gwynns_island.html"))
    print("[+] Generated: gwynns_island.html (exploratory screening pilot)")

if __name__ == "__main__":
    main()
