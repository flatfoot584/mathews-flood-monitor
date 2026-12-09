"""CSV compaction and archive writers (moved unchanged from ingest_realtime)."""
import ast
from runtime_safety import atomic_write_csv
import csv
from datetime import datetime, timezone
import json
import os



def compact_streets(value):
    """Reduce a community_streets cell to {street: depth_in}.

    Street names, inverts and descriptions are static (see micro_topography),
    so CSVs keep only the per-hour depth. Idempotent; accepts the legacy
    Python-dict repr, JSON, or a dict. Unparseable values pass through.
    """
    parsed = value
    if isinstance(value, str):
        text = value.strip()
        if not text.startswith('{'):
            return value
        try:
            parsed = json.loads(text)
        except ValueError:
            try:
                parsed = ast.literal_eval(text)
            except (ValueError, SyntaxError):
                return value
    if not isinstance(parsed, dict):
        return value
    compact = {name: (item.get('depth_in') if isinstance(item, dict) else item)
               for name, item in parsed.items()}
    return json.dumps(compact, separators=(',', ':'))


def compact_csv_row(row):
    """Copy of a row with the bulky street column compacted (input untouched)."""
    if 'community_streets' not in row:
        return row
    out = dict(row)
    out['community_streets'] = compact_streets(row['community_streets'])
    return out


def update_archive_observations(archive_path, hourly_obs):
    """
    Appends new completed hourly observations to a permanent cumulative archive CSV.
    Deduplicates by timestamp_utc so reruns never duplicate data.
    Dynamically expands header fields if new sensor products are added over time.
    """
    now_utc = datetime.now(timezone.utc)
    current_hour_utc = now_utc.replace(minute=0, second=0, microsecond=0)
    
    existing_timestamps = set()
    updated = 0
    rows_by_timestamp = {}
    existing_rows = []
    headers = []
    migrated = 0
    
    if os.path.exists(archive_path):
        with open(archive_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames:
                headers = list(reader.fieldnames)
            for row in reader:
                compacted = compact_csv_row(row)
                if compacted is not row:
                    migrated += compacted['community_streets'] != row['community_streets']
                row = compacted
                existing_timestamps.add(row.get("timestamp_utc", ""))
                existing_rows.append(row)
                rows_by_timestamp[row.get("timestamp_utc", "")] = row
                
    # Dynamically expand headers to include any newly introduced columns from hourly_obs
    hourly_obs = [compact_csv_row(o) for o in (hourly_obs or [])]
    for obs in hourly_obs:
        for k in obs.keys():
            if k not in headers:
                headers.append(k)
        
    added = 0
    for obs in hourly_obs:
        ts_str = obs.get("timestamp_utc", "")
        if not ts_str:
            continue
        try:
            ts_dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc)
            # Only archive completed past hours so readings are final
            if ts_dt >= current_hour_utc:
                continue
        except Exception:
            pass
            
        if ts_str in existing_timestamps:
            previous = rows_by_timestamp.get(ts_str, {})
            # Repair previously missing fields; never replace a good measurement with missing data.
            for key, value in obs.items():
                if value not in (None, "") and previous.get(key) in (None, ""):
                    previous[key] = value
                    updated += 1
        else:
            existing_rows.append(obs)
            rows_by_timestamp[ts_str] = obs
            existing_timestamps.add(ts_str)
            added += 1
            
    if (added > 0 or updated > 0 or migrated > 0 or not os.path.exists(archive_path)) and headers:
        existing_rows.sort(key=lambda r: r.get("timestamp_utc", ""))
        # Atomic replace: a crash mid-write can never leave a truncated archive.
        atomic_write_csv(archive_path, existing_rows, headers)

    return added, len(existing_rows)


def write_csv(filepath, rows, fieldnames):
    """Write list of dictionaries to CSV atomically."""
    atomic_write_csv(filepath, [compact_csv_row(r) for r in rows], fieldnames)
