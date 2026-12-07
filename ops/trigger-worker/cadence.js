// Calm / event cadence decision for the flood pipeline (pure; no I/O, so it is unit-tested).
//
// The Worker wakes every 15 minutes (the gauge posts a reading every 5 min, ~23 min late).
// This decides whether that wake-up should start a pipeline run, based on the age of the
// last published status and how "elevated" conditions are:
//
//   calm      -> run when the last status is >= CALM_MIN_AGE_MIN old   (~every 30 min)
//   elevated  -> run when the last status is >= EVENT_MIN_AGE_MIN old  (~every 15 min)
//
// Why calm stays at ~30 min: the site marks data stale at 90 min (runtime_safety.MAX_DATA_AGE_MINUTES)
// and gauge readings are already ~23-29 min old, so 30 min leaves room for one missed run.
//
// Fail-safe: any missing/unparseable/old status means DISPATCH. The check can only make the
// pipeline run more often than the calm default, never leave it unchecked.

export const CALM_MIN_AGE_MIN = 25;    // 15-min ticks => runs on every 2nd tick (~30 min)
export const EVENT_MIN_AGE_MIN = 12;   // runs on every tick (~15 min)
export const STALE_AFTER_MIN = 90;     // matches MAX_DATA_AGE_MINUTES in runtime_safety.py

// Forecast-driven triggers only count when the forecast peak is this close (hours). A flood
// forecast 40 h out does not need 15-minute polling yet; the 30-min calm cadence still tracks it.
// Thresholds were tuned by replaying 200 real statuses (Nov 1 - Dec 6 2026): this setting puts
// ~27% of that (unusually stormy) period in event mode.
export const FORECAST_HORIZON_HOURS = 12;

const OFFICIAL_ALERT_WORDS = /flood|surge|tropical|hurricane|storm|coastal|nor'?easter|gale/i;

export function parseStatusTime(value) {
  // Status times look like "2026-12-07 04:29:08 UTC".
  if (typeof value !== 'string') return NaN;
  const match = value.trim().match(/^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2}:\d{2})(?:\.\d+)?(?: UTC|Z|\+00:00)$/);
  return match ? Date.parse(`${match[1]}T${match[2]}Z`) : NaN;
}

// Outlook times look like "2026-12-07 08:00:00 EST" (local, with zone abbreviation).
export function parseLocalTime(value) {
  if (typeof value !== 'string') return NaN;
  const match = value.trim().match(/^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2}) (EST|EDT)$/);
  if (!match) return NaN;
  const offset = match[3] === 'EDT' ? '-04:00' : '-05:00';
  return Date.parse(`${match[1]}T${match[2]}${offset}`);
}

const num = (value) => (typeof value === 'number' && Number.isFinite(value) ? value : null);

// Returns a list of human-readable reasons conditions are elevated (empty list => calm).
export const DEFAULTS = {
  horizonHours: FORECAST_HORIZON_HOURS,
  q90Margin: 0.25,       // forecast q90 peak within this many ft of the action stage (null = off)
  risingFtPerHr: 0.5,    // 3-h stage trend that counts as "rising fast"; normal tidal swing exceeds 0.2 (null = off)
};

export function elevatedReasons(status, nowMs = Date.now(), options = {}) {
  const { horizonHours, q90Margin, risingFtPerHr } = { ...DEFAULTS, ...options };
  const reasons = [];
  const quality = status.data_quality || {};
  if (quality.state !== 'healthy') reasons.push(`data quality ${quality.state || 'unknown'}`);

  const current = status.current_conditions || {};
  const outlook = status.forecast_48h_outlook || {};
  const action = num(current.action_stage_threshold_ft) ?? 4.0;
  const stage = num(current.ware_river_stage_mllw_ft);
  const trend = num(current.stage_trend_3h_ft_per_hr);

  if ((num(current.flood_risk_tier) ?? 0) >= 1) reasons.push(`current tier ${current.flood_risk_tier}`);

  // Forecast triggers: only when the peak is within the horizon. An unreadable peak time is
  // treated as near (fail-safe), as is a peak time already in the past.
  const peakAt = parseLocalTime(outlook.peak_forecast_stage_time_local);
  const peakNear = Number.isNaN(peakAt) || (peakAt - nowMs) / 3600000 <= horizonHours;
  if (peakNear) {
    if ((num(outlook.peak_risk_tier) ?? 0) >= 1) reasons.push(`forecast peak tier ${outlook.peak_risk_tier} within ${horizonHours} h`);
    if ((num(outlook.hours_at_or_above_action_stage) ?? 0) > 0) reasons.push(`forecast at/above action stage within ${horizonHours} h`);
    const q90 = num(outlook.peak_forecast_stage_q90_ft);
    if (q90Margin !== null && q90 !== null && q90 >= action - q90Margin) reasons.push(`forecast q90 peak ${q90} ft near action stage within ${horizonHours} h`);
  }
  if (stage !== null && stage >= action - 1.0) reasons.push(`stage ${stage} ft within 1 ft of action stage`);
  if (risingFtPerHr !== null && stage !== null && trend !== null && stage >= action - 1.5 && trend >= risingFtPerHr) {
    reasons.push(`stage ${stage} ft rising ${trend} ft/h`);
  }

  const alerts = ((status.official_nws_alerts || {}).alerts) || [];
  for (const alert of alerts) {
    if (OFFICIAL_ALERT_WORDS.test(`${alert.event || ''}`)) reasons.push(`NWS: ${alert.event}`);
  }
  return reasons;
}

// status: parsed latest_status.json or null when it could not be fetched/parsed.
export function decide(status, nowMs) {
  if (!status || typeof status !== 'object') {
    return { dispatch: true, mode: 'unknown', reason: 'status unavailable' };
  }
  const generated = parseStatusTime(status.status_generated_at_utc);
  if (Number.isNaN(generated)) return { dispatch: true, mode: 'unknown', reason: 'status time unreadable' };
  const ageMin = (nowMs - generated) / 60000;
  if (ageMin < 0) return { dispatch: true, mode: 'unknown', reason: 'status time in the future', ageMin };
  if (ageMin >= STALE_AFTER_MIN) return { dispatch: true, mode: 'stale', reason: `status ${Math.round(ageMin)} min old`, ageMin };

  const reasons = elevatedReasons(status, nowMs);
  const mode = reasons.length ? 'event' : 'calm';
  const threshold = mode === 'event' ? EVENT_MIN_AGE_MIN : CALM_MIN_AGE_MIN;
  return {
    dispatch: ageMin >= threshold,
    mode,
    reason: reasons.length ? reasons.join('; ') : 'conditions calm',
    ageMin: Math.round(ageMin * 10) / 10,
    threshold,
  };
}
