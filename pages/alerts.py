"""Mobile alerts page (alerts.html) and the subscribe.html redirect. Split out of generate_dashboard.py unchanged (refactor step 1)."""
import resident_ui
from pages.common import DEFAULT_NTFY_TOPIC, NTFY_SERVER, safe_template

# ==============================================================================
# 2. PAGE 2: ALERTS.HTML (INSTANT MOBILE ALERTS & SUBSCRIPTION GUIDE)
# ==============================================================================
@safe_template
def build_alerts_html(status):
    return resident_ui.alerts(status, NTFY_SERVER, DEFAULT_NTFY_TOPIC)

def build_subscribe_redirect():
    """subscribe.html is a thin redirect: two near-identical signup pages confused users."""
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
            '<meta http-equiv="refresh" content="0; url=alerts.html">'
            '<title>Subscribe | Mathews Flood Monitor</title></head>'
            '<body><p>This page has moved. <a href="alerts.html">Continue to mobile alerts setup</a>.</p></body></html>')
