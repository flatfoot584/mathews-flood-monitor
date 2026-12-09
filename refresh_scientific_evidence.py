"""Refresh models/scientific_evidence.json in place.

Every pipeline run (no private data needed):
  * metadata.refreshed_at_utc and metadata.live_verification_updated_at_utc
  * prospective_verification: snapshot of models/live_verification.json summary

On demand, locally only (reads the private ground_truth_observations.csv):
  python3 refresh_scientific_evidence.py --from-ground-truth
  * dataset_characteristics counts/distributions
  * stage2_inundation: the published formula comes from the zone file (zones/blackwater.json). Headline
    r2/MAE/RMSE are leave-one-EVENT-out (each event of consecutive observation dates is predicted by a model
    whose onset was refit without it); in-sample scores and leave-one-year-out CV are kept as secondary figures
Raw observer records are never published; only aggregates are written.
"""
import csv
import json
import math
import statistics as st
import sys
from datetime import datetime, timezone
from pathlib import Path

from runtime_safety import atomic_write_json
from zones import default_zone

EVIDENCE = Path('models/scientific_evidence.json')
LIVE = Path('models/live_verification.json')
GROUND_TRUTH = Path('ground_truth_observations.csv')


def _load(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def _dist(values):
    v = sorted(values)
    q = lambda p: v[min(len(v) - 1, int(round(p * (len(v) - 1))))]
    return {'min': round(v[0], 2), 'max': round(v[-1], 2), 'mean': round(st.mean(v), 2),
            'std': round(st.pstdev(v), 2), 'p25': round(q(.25), 2), 'median': round(q(.5), 2),
            'p75': round(q(.75), 2), 'iqr': round(q(.75) - q(.25), 2)}


def _pearson(xs, ys):
    mx, my = st.mean(xs), st.mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy)


def _fit_hinge(pts):
    best = None
    for i in range(80):
        t = 3.7 + 0.01 * i
        z = [(max(0.0, s - t), d) for s, d, _ in pts]
        den = sum(a * a for a, _ in z)
        if not den:
            continue
        m = sum(a * b for a, b in z) / den
        err = sum((m * a - b) ** 2 for a, b in z)
        if best is None or err < best[0]:
            best = (err, m, t)
    return best[1], best[2]


EVENT_GAP_DAYS = 2        # observation dates this close together belong to one event
HIGH_END_STAGE_FT = 5.0


def _events(pts):
    """Group (stage, depth, date) points into events: consecutive observation dates <= EVENT_GAP_DAYS apart."""
    from datetime import date
    ordered = sorted(pts, key=lambda p: p[2])
    events, current, last = [], [], None
    for p in ordered:
        day = date.fromisoformat(p[2])
        if last is not None and (day - last).days > EVENT_GAP_DAYS:
            events.append(current)
            current = []
        current.append(p)
        last = day
    if current:
        events.append(current)
    return events


def _fit_onset(points, slope):
    """Physical model: depth = slope * (stage - onset). L1-optimal onset for a fixed slope = median(stage - depth/slope)."""
    flooded = [s - d / slope for s, d, _ in points if d > 0]
    return st.median(flooded) if flooded else None


def _predict(stage, slope, onset, gate):
    return max(0.0, slope * (stage - onset)) if stage >= gate else 0.0


def leave_one_event_out(pts, slope, gate, min_flooded_train=30):
    """Held-out predictions: every event is predicted by a model fit without it."""
    results = []
    events = _events(pts)
    for i, held in enumerate(events):
        train = [p for j, e in enumerate(events) if j != i for p in e]
        if sum(1 for p in train if p[1] > 0) < min_flooded_train:
            continue
        onset = _fit_onset(train, slope)
        results += [(s, d, _predict(s, slope, onset, gate), i) for s, d, _ in held]
    return results, len(events)


def refresh_ground_truth(evidence):
    rows = list(csv.DictReader(GROUND_TRUTH.open(encoding='utf-8')))
    pts = [(float(r['ware_river_stage_ft']), float(r['flood_depth_in']), r['date'])
           for r in rows if r.get('ware_river_stage_ft') and r.get('flood_depth_in')]
    stages = [p[0] for p in pts]
    depths = [p[1] for p in pts]
    flooded = [p for p in pts if p[1] > 0]
    ds = evidence.setdefault('dataset_characteristics', {})
    ds.update({
        'total_observations': len(rows),
        'valid_numerical_pairs': len(pts),
        'flooded_observations': len(flooded),
        'zero_flood_observations': len(pts) - len(flooded),
        'qualitative_notes_only': len(rows) - len(pts),
        'ware_river_stage_distribution_ft': _dist(stages),
        'flood_depth_distribution_in': _dist(depths),
        'correlation_overall_r': round(_pearson(stages, depths), 4),
        'correlation_flooded_r': round(_pearson([p[0] for p in flooded], [p[1] for p in flooded]), 4),
    })
    ds['correlation_flooded_r2'] = round(ds['correlation_flooded_r'] ** 2, 4)
    dates = sorted(p[2] for p in pts)
    ds['observation_date_range'] = [dates[0], dates[-1]]

    zone = default_zone()
    slope, intercept = zone.benchmark_slope_in_per_ft, zone.benchmark_intercept_in
    gate = zone.flood_stage_threshold_ft
    onset = -intercept / slope
    s2 = evidence.setdefault('model_performance', {}).setdefault('stage2_inundation', {})
    pred = [max(0.0, slope * s + intercept) if s >= gate else 0.0 for s in stages]
    resid = [p - d for p, d in zip(pred, depths)]
    mean_d = st.mean(depths)
    mae_in_sample = round(st.mean(abs(r) for r in resid), 2)
    rmse_in_sample = round(math.sqrt(st.mean(r * r for r in resid)), 2)
    r2_in_sample = round(1 - sum(r * r for r in resid) / sum((d - mean_d) ** 2 for d in depths), 4)

    held, n_events = leave_one_event_out(pts, slope, gate)
    h_err = [p - d for _, d, p, _ in held]
    h_mean = st.mean(d for _, d, _, _ in held)
    high = [(s, d, p) for s, d, p, _ in held if s >= HIGH_END_STAGE_FT]
    fl = [(s, d, p) for s, d, p, _ in held if d > 0]
    by_event = {}
    for s, d, p, i in held:
        if i not in by_event or d > by_event[i][1]:
            by_event[i] = (s, d, p)
    peaks = sorted(by_event.values(), key=lambda x: -x[1])[:6]
    s2.update({
        'model_type': 'Physical threshold inundation model (12 in/ft rise above a fitted local onset)',
        'formula': f'Depth (in) = max(0.0, {slope:g} * Stage_ft - {abs(intercept):g})',
        'slope_in_per_ft': slope,
        'slope_in_per_tenth_ft': round(slope / 10, 3),
        'intercept_in': intercept,
        'tipping_point_threshold_mllw_ft': round(onset, 2),
        'tipping_point_threshold_navd88_ft': round(onset + zone.datum_offset_navd88_minus_mllw_ft, 2),
        'flood_stage_gate_mllw_ft': gate,
        'evaluation_samples': len(pts),
        'validation_method': 'leave-one-event-out',
        'validation_events': n_events,
        'validation_observations': len(held),
        'r2': round(1 - sum(e * e for e in h_err) / sum((d - h_mean) ** 2 for _, d, _, _ in held), 4),
        'mae_inches': round(st.mean(abs(e) for e in h_err), 2),
        'rmse_inches': round(math.sqrt(st.mean(e * e for e in h_err)), 2),
        'bias_inches': round(st.mean(h_err), 2),
        'flooded_subset_mae_inches': round(st.mean(abs(p - d) for _, d, p in fl), 2),
        'flooded_subset_rmse_inches': round(math.sqrt(st.mean((p - d) ** 2 for _, d, p in fl)), 2),
        'high_end_stage_ft': HIGH_END_STAGE_FT,
        'high_end_observations': len(high),
        'high_end_mae_inches': round(st.mean(abs(p - d) for _, d, p in high), 2) if high else None,
        'high_end_bias_inches': round(st.mean(p - d for _, d, p in high), 2) if high else None,
        'largest_events_held_out': [{'stage_ft': s_, 'observed_in': d_, 'predicted_in': round(p_, 1)} for s_, d_, p_ in peaks],
        'r2_in_sample': r2_in_sample,
        'mae_in_sample_inches': mae_in_sample,
        'rmse_in_sample_inches': rmse_in_sample,
    })
    cv = []
    for year in sorted({p[2][:4] for p in pts}):
        train = [p for p in pts if p[2][:4] != year]
        test = [p for p in pts if p[2][:4] == year]
        if not train or not test:
            continue
        m, t = _fit_hinge(train)
        cv.append({'held_out_year': year, 'n': len(test),
                   'mae_in': round(st.mean(abs(max(0.0, m * (s - t)) - d) for s, d, _ in test), 2),
                   'fitted_slope_in_per_ft': round(m, 2), 'fitted_threshold_ft': round(t, 2)})
    s2['leave_one_year_out_cv'] = cv
    s2['note'] = ('Headline scores are leave-one-event-out at a single benchmark location: each event (observation dates '
                  'within 2 days) is predicted by a model whose onset was refit without it. In-sample scores are kept for '
                  'comparison and are not a validation. Streets and sectors other than the benchmark have no independent '
                  'depth validation. Observations cover flood-likely periods only and are thin above 5 ft.')


def refresh(from_ground_truth=False, now=None):
    evidence = _load(EVIDENCE) or {}
    now = now or datetime.now(timezone.utc)
    meta = evidence.setdefault('metadata', {})
    stamp = now.strftime('%Y-%m-%d %H:%M:%S UTC')
    meta['refreshed_at_utc'] = stamp
    if from_ground_truth:
        refresh_ground_truth(evidence)
        meta['generated_at_utc'] = stamp
        meta['observation_statistics_as_of_utc'] = stamp
        dr = evidence['dataset_characteristics'].get('observation_date_range')
        if dr:
            meta['study_period'] = f'{dr[0]} to {dr[1]}'
    else:
        meta.setdefault('observation_statistics_as_of_utc', meta.get('generated_at_utc'))
    live = _load(LIVE)
    if live and live.get('summary'):
        meta['live_verification_updated_at_utc'] = live.get('updated_at_utc')
        evidence['prospective_verification'] = {
            'source': 'models/live_verification.json',
            'updated_at_utc': live.get('updated_at_utc'),
            'issued_rows': live.get('issued_rows'),
            'summary': live['summary'],
        }
    atomic_write_json(EVIDENCE, evidence)
    return evidence


if __name__ == '__main__':
    refresh(from_ground_truth='--from-ground-truth' in sys.argv)
    print('[+] Refreshed models/scientific_evidence.json')
