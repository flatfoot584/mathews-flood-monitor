"""Resident guide page (guide.html). Split out of generate_dashboard.py unchanged (refactor step 1)."""

from pages.common import build_shared_footer, build_shared_navbar, safe_template

# ==============================================================================
# 4. PAGE 4: GUIDE.HTML (FLOOD TIERS & DEFINITIONS)
# ==============================================================================
@safe_template
def build_guide_html(status):
    navbar_html = build_shared_navbar("guide", status)
    footer_html = build_shared_footer(status)

    return f"""<!DOCTYPE html>
<html lang="en" class="scroll-smooth">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Flood Severity Guide & Definitions — Mathews County Flood Monitor</title>
  <meta name="description" content="Visual guide to coastal flood risk tiers, vehicle depth safety limits, and plain-English definitions for Mathews County, VA.">
  
  <link rel="stylesheet" href="assets/tailwind.css">
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css" integrity="sha384-t1nt8BQoYMLFN5p42tRAtuAAFQaCQODekUVeKKZrEnEyp4H2R0RHFz0KWpmj7i8g" crossorigin="anonymous">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');
    body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }}
    .font-mono {{ font-family: 'JetBrains Mono', monospace; }}
  </style>
</head>
<body class="bg-slate-50 text-slate-900 min-h-screen flex flex-col antialiased">

  {navbar_html}

  <main id="main-content" class="flex-grow max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-12 w-full">

    <!-- Hero Header -->
    <section class="space-y-3">
      <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-100 text-sky-800 text-xs font-bold uppercase tracking-wider">
        <i class="fa-solid fa-ruler-vertical"></i> Flood Risk Guide
      </div>
      <h1 class="text-3xl sm:text-4xl lg:text-5xl font-black text-slate-900 tracking-tight leading-tight">
        Understanding the Flood Tiers & Tidal Physics
      </h1>
      <p class="text-lg text-slate-600 leading-relaxed max-w-3xl">
        Clear, visual explanations of the 4 coastal flood severity tiers, vehicle driving limits, and plain-English translations of confusing marine terminology.
      </p>
    </section>

    <!-- 1. THE 4 FLOOD TIERS -->
    <section class="space-y-6">
      <h2 class="text-2xl font-bold text-slate-900 flex items-center gap-2">
        <i class="fa-solid fa-layer-group text-sky-600"></i>
        The 4 Risk Severity Tiers
      </h2>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-6">
        <!-- Tier 0 Card -->
        <div class="bg-white rounded-2xl p-6 border-2 border-emerald-300 shadow-sm space-y-3">
          <div class="flex items-center justify-between">
            <span class="px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-xs font-bold uppercase tracking-wider">
              <i class="fa-solid fa-circle-check mr-1"></i> Tier 0
            </span>
            <span class="text-xs font-mono font-bold text-slate-500">Stage &lt; 4.0' MLLW</span>
          </div>
          <h3 class="text-xl font-extrabold text-slate-900">Normal / Safe Conditions</h3>
          <div class="text-sm text-emerald-700 font-semibold font-mono">Ground Flood Depth: 0.0 inches</div>
          <p class="text-xs text-slate-600 leading-relaxed">
            Water is fully contained within natural marsh channels and roadside ditch beds. No road or lawn inundation.
          </p>
          <div class="pt-2 border-t border-slate-100 text-xs text-slate-700 space-y-1">
            <div><strong>Vehicles:</strong> No modeled tidal inundation; verify rainfall and actual road conditions.</div>
            <div><strong>Action:</strong> None required.</div>
          </div>
        </div>

        <!-- Tier 1 Card -->
        <div class="bg-white rounded-2xl p-6 border-2 border-amber-300 shadow-sm space-y-3">
          <div class="flex items-center justify-between">
            <span class="px-3 py-1 rounded-full bg-amber-100 text-amber-800 text-xs font-bold uppercase tracking-wider">
              <i class="fa-solid fa-triangle-exclamation mr-1"></i> Tier 1
            </span>
            <span class="text-xs font-mono font-bold text-slate-500">Stage 4.0' – 4.3' MLLW</span>
          </div>
          <h3 class="text-xl font-extrabold text-slate-900">Nuisance Flooding / Ditches Full</h3>
          <div class="text-sm text-amber-700 font-semibold font-mono">Ground Flood Depth: 1.0" – 4.0" (Low Spots)</div>
          <p class="text-xs text-slate-600 leading-relaxed">
            Ditch beds are brim-full. Water begins backing up through driveway culvert pipes and creeps into low grassy depressions.
          </p>
          <div class="pt-2 border-t border-slate-100 text-xs text-slate-700 space-y-1">
            <div><strong>Vehicles:</strong> Avoid flooded culvert dips; do not drive into standing water.</div>
            <div><strong>Action:</strong> Keep pets inside; check ditch pipes for debris.</div>
          </div>
        </div>

        <!-- Tier 2 Card -->
        <div class="bg-white rounded-2xl p-6 border-2 border-orange-300 shadow-sm space-y-3">
          <div class="flex items-center justify-between">
            <span class="px-3 py-1 rounded-full bg-orange-100 text-orange-800 text-xs font-bold uppercase tracking-wider">
              <i class="fa-solid fa-car-burst mr-1"></i> Tier 2
            </span>
            <span class="text-xs font-mono font-bold text-slate-500">Stage 4.4' – 4.7' MLLW</span>
          </div>
          <h3 class="text-xl font-extrabold text-slate-900">Moderate Flooding / Driveway Impassable</h3>
          <div class="text-sm text-orange-700 font-semibold font-mono">Driveway Depth: 5.0" – 8.0"</div>
          <p class="text-xs text-slate-600 leading-relaxed">
            Water sheets completely across the main driveway. Road edges disappear underwater.
          </p>
          <div class="pt-2 border-t border-slate-100 text-xs text-slate-700 space-y-1">
            <div><strong>Vehicles:</strong> Passenger cars & sedans <strong>BLOCKED</strong>. Do not enter flooded roads in any vehicle.</div>
            <div><strong>Action:</strong> Move cars to high ground before high tide; plan travel around low tide.</div>
          </div>
        </div>

        <!-- Tier 3 Card -->
        <div class="bg-white rounded-2xl p-6 border-2 border-red-300 shadow-sm space-y-3">
          <div class="flex items-center justify-between">
            <span class="px-3 py-1 rounded-full bg-red-100 text-red-800 text-xs font-bold uppercase tracking-wider">
              <i class="fa-solid fa-triangle-exclamation mr-1"></i> Tier 3
            </span>
            <span class="text-xs font-mono font-bold text-slate-500">Stage &ge; 4.8' MLLW</span>
          </div>
          <h3 class="text-xl font-extrabold text-slate-900">Severe Inundation / Property Submerged</h3>
          <div class="text-sm text-red-700 font-semibold font-mono">Yard Depth: 9.0" – 15.0"+</div>
          <p class="text-xs text-slate-600 leading-relaxed">
            "Island" conditions. Lawns, ditches, and access roads merge into continuous open water. Approaching garage apron.
          </p>
          <div class="pt-2 border-t border-slate-100 text-xs text-slate-700 space-y-1">
            <div><strong>Vehicles:</strong> All standard vehicles <strong>IMPASSABLE</strong>. High risk of stall or float.</div>
            <div><strong>Action:</strong> Emergency access only. Do not attempt to drive through floodwaters.</div>
          </div>
        </div>
      </div>
    </section>

    <!-- 2. VEHICLE WATER DEPTH SAFETY GUIDE -->
    <section class="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 shadow-sm space-y-5">
      <h2 class="text-xl sm:text-2xl font-bold text-slate-900 flex items-center gap-2">
        <i class="fa-solid fa-car text-sky-600"></i>
        Vehicle Water Depth Danger Limits
      </h2>
      <p class="text-xs sm:text-sm text-slate-600">
        Salt water is corrosive and electrically conductive. Even shallow depths cause catastrophic vehicle damage.
      </p>

      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
        <div class="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
          <div class="text-emerald-700 font-black text-xl font-mono">3 Inches</div>
          <div class="font-bold text-xs text-slate-900">Shallow water still poses a hazard</div>
          <p class="text-[11px] text-slate-600">Do not enter floodwater in any vehicle. Even shallow water can hide road damage, current and deeper areas.</p>
        </div>

        <div class="p-4 rounded-xl bg-orange-50 border border-orange-200 space-y-1.5">
          <div class="text-orange-700 font-black text-xl font-mono">6 Inches</div>
          <div class="font-bold text-xs text-orange-900">Loss of control hazard</div>
          <p class="text-[11px] text-orange-800">Six inches of moving water can knock a person down. Water depth does not establish that a road is safe to cross.</p>
        </div>

        <div class="p-4 rounded-xl bg-red-50 border border-red-200 space-y-1.5">
          <div class="text-red-700 font-black text-xl font-mono">12+ Inches</div>
          <div class="font-bold text-xs text-red-900">Buoyant / Floating Hazard</div>
          <p class="text-[11px] text-red-800">Water displaces vehicle weight. Cars float and can be swept off submerged road shoulders into ditch beds.</p>
        </div>
      </div>
    </section>

    <section class="resident-card"><h2>Save the monitor for offline viewing</h2><p>On iPhone, open the site in Safari and use Share, then Add to Home Screen. On Android or a supported desktop browser, use its Install or Add to Home Screen option. Visit the dashboard online first to save the main pages.</p><p>Offline pages retain their original timestamps and show an offline notice. Forecasts do not update offline; external warnings and map tiles may be unavailable. Mobile ntfy alerts are configured separately.</p></section>
    <!-- 3. PLAIN-ENGLISH GLOSSARY -->
    <section class="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 shadow-sm space-y-6">
      <h2 class="text-xl sm:text-2xl font-bold text-slate-900 flex items-center gap-2">
        <i class="fa-solid fa-spell-check text-sky-600"></i>
        Demystifying Marine & Coastal Jargon
      </h2>

      <div class="space-y-4 text-xs sm:text-sm">
        <div class="border-b border-slate-200 pb-4 space-y-1">
          <h3 class="font-bold text-slate-900 text-base">MLLW (Mean Lower Low Water) vs NAVD88</h3>
          <p class="text-slate-600 leading-relaxed">
            <strong>MLLW</strong> is a tidal datum referenced to the average lowest daily tide — boaters and NOAA tide tables use this because it keeps water levels as positive numbers. <strong>NAVD88</strong> is a fixed national topographic elevation datum used by surveyors.
          </p>
          <div class="font-mono text-xs bg-slate-100 p-2 rounded text-slate-700 mt-1">
            Local Mathews Conversion: NAVD88 (ft) = MLLW (ft) - 1.64 ft
          </div>
        </div>

        <div class="border-b border-slate-200 pb-4 space-y-1">
          <h3 class="font-bold text-slate-900 text-base">Storm Surge Residual</h3>
          <p class="text-slate-600 leading-relaxed">
            The difference between the <em>verified water level</em> and the <em>predicted astronomical tide</em>. If NOAA predicted high tide at 2.5 ft, but the river reached 4.1 ft, the surge residual is <strong>+1.6 ft</strong>.
          </p>
        </div>

        <div class="border-b border-slate-200 pb-4 space-y-1">
          <h3 class="font-bold text-slate-900 text-base">Along-Bay Wind Vector (Wind Set-Up)</h3>
          <p class="text-slate-600 leading-relaxed">
            The Chesapeake Bay runs approximately north-to-south (20&deg; azimuth). Winds blowing from <strong>NNE, NE, and E</strong> act like a giant snowplow, forcing open-bay water down the Chesapeake and piling it into Mobjack Bay where it cannot escape.
          </p>
        </div>

        <div class="space-y-1">
          <h3 class="font-bold text-slate-900 text-base">Compound Pluvial Flooding</h3>
          <p class="text-slate-600 leading-relaxed">
            When high bay water plugs the drainage ditches, local rain has nowhere to drain. Even 2 inches of rain during a moderate high tide causes serious flooding that wouldn't occur on a dry day.
          </p>
        </div>
      </div>
    </section>

  </main>

  {footer_html}
</body>
</html>
"""
