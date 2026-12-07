import test from 'node:test';
import assert from 'node:assert/strict';
import { decide, elevatedReasons, parseStatusTime, parseLocalTime } from './cadence.js';

const T0 = Date.parse('2026-12-07T04:29:08Z');
const minutes = (m) => T0 + m * 60000;

function status(overrides = {}) {
  return {
    status_generated_at_utc: '2026-12-07 04:29:08 UTC',
    data_quality: { state: 'healthy' },
    current_conditions: { action_stage_threshold_ft: 4.0, ware_river_stage_mllw_ft: 1.8, flood_risk_tier: 0, stage_trend_3h_ft_per_hr: -0.4 },
    forecast_48h_outlook: { peak_risk_tier: 0, hours_at_or_above_action_stage: 0, peak_forecast_stage_q90_ft: 3.3 },
    official_nws_alerts: { alerts: [] },
    ...overrides,
  };
}
const withCurrent = (c) => status({ current_conditions: { ...status().current_conditions, ...c } });
const withOutlook = (o) => status({ forecast_48h_outlook: { ...status().forecast_48h_outlook, ...o } });

test('parses status timestamps and rejects junk', () => {
  assert.equal(parseStatusTime('2026-12-07 04:29:08 UTC'), T0);
  assert.equal(parseStatusTime('2026-12-07T04:29:08Z'), T0);
  for (const bad of [null, undefined, '', 'yesterday', 12345]) assert.ok(Number.isNaN(parseStatusTime(bad)));
});

test('calm: runs about every 30 min (skip at 15, run at 30)', () => {
  assert.equal(decide(status(), minutes(14.5)).dispatch, false);
  assert.equal(decide(status(), minutes(14.5)).mode, 'calm');
  assert.equal(decide(status(), minutes(29.5)).dispatch, true);
  assert.equal(decide(status(), minutes(25)).dispatch, true);
});

test('event: runs on every 15-min tick', () => {
  const s = withCurrent({ flood_risk_tier: 1 });
  assert.equal(decide(s, minutes(14.5)).dispatch, true);
  assert.equal(decide(s, minutes(14.5)).mode, 'event');
  assert.equal(decide(s, minutes(5)).dispatch, false);   // a run just finished: do not pile on
});

test('each elevated trigger is detected', () => {
  const cases = {
    'degraded data': status({ data_quality: { state: 'degraded' } }),
    'current tier': withCurrent({ flood_risk_tier: 2 }),
    'forecast peak tier': withOutlook({ peak_risk_tier: 1 }),
    'hours at action stage': withOutlook({ hours_at_or_above_action_stage: 3 }),
    'q90 near action stage': withOutlook({ peak_forecast_stage_q90_ft: 3.8 }),
    'stage within 1 ft': withCurrent({ ware_river_stage_mllw_ft: 3.2 }),
    'rising fast': withCurrent({ ware_river_stage_mllw_ft: 2.8, stage_trend_3h_ft_per_hr: 0.6 }),
    'NWS flood alert': status({ official_nws_alerts: { alerts: [{ event: 'Coastal Flood Advisory' }] } }),
  };
  for (const [name, s] of Object.entries(cases)) {
    assert.ok(elevatedReasons(s).length > 0, `${name} should be elevated`);
  }
});

test('calm conditions and unrelated alerts stay calm', () => {
  assert.deepEqual(elevatedReasons(status()), []);
  const wind = status({ official_nws_alerts: { alerts: [{ event: 'Dense Fog Advisory' }] } });
  assert.deepEqual(elevatedReasons(wind), []);
  assert.deepEqual(elevatedReasons(withCurrent({ ware_river_stage_mllw_ft: 2.8, stage_trend_3h_ft_per_hr: 0.3 })), []);  // ordinary tidal swing
});

test('fail-safe: missing, unreadable, future or stale status always dispatches', () => {
  assert.deepEqual(decide(null, T0).dispatch, true);
  assert.equal(decide({}, T0).dispatch, true);
  assert.equal(decide(status({ status_generated_at_utc: 'garbage' }), T0).dispatch, true);
  assert.equal(decide(status(), minutes(-5)).dispatch, true);
  const stale = decide(status(), minutes(91));
  assert.equal(stale.dispatch, true);
  assert.equal(stale.mode, 'stale');
});

test('never skips more than the calm default: a calm status is never held past 30 min', () => {
  for (let m = 25; m < 90; m += 1) assert.equal(decide(status(), minutes(m)).dispatch, true);
});

test('missing optional fields do not crash and default to calm', () => {
  const minimal = { status_generated_at_utc: '2026-12-07 04:29:08 UTC', data_quality: { state: 'healthy' } };
  assert.equal(decide(minimal, minutes(10)).mode, 'calm');
});

test('forecast triggers only count when the peak is within the horizon', () => {
  const far = withOutlook({ peak_risk_tier: 2, hours_at_or_above_action_stage: 6, peak_forecast_stage_q90_ft: 5.0,
                            peak_forecast_stage_time_local: '2026-12-08 20:00:00 EST' });   // ~39 h after T0
  assert.deepEqual(elevatedReasons(far, T0), []);
  const near = withOutlook({ peak_risk_tier: 2, peak_forecast_stage_time_local: '2026-12-07 10:00:00 EST' }); // ~10.5 h
  assert.ok(elevatedReasons(near, T0).length > 0);
  const unreadable = withOutlook({ peak_risk_tier: 1, peak_forecast_stage_time_local: 'soon' });
  assert.ok(elevatedReasons(unreadable, T0).length > 0, 'unreadable peak time must be treated as near');
  const past = withOutlook({ peak_risk_tier: 1, peak_forecast_stage_time_local: '2026-12-06 20:00:00 EST' });
  assert.ok(elevatedReasons(past, T0).length > 0, 'a peak already underway counts');
});

test('local time parsing honours EST and EDT', () => {
  assert.equal(parseLocalTime('2026-12-07 08:00:00 EST'), Date.parse('2026-12-07T13:00:00Z'));
  assert.equal(parseLocalTime('2026-07-07 08:00:00 EDT'), Date.parse('2026-07-07T12:00:00Z'));
  assert.ok(Number.isNaN(parseLocalTime('2026-12-07 08:00:00')));
});
