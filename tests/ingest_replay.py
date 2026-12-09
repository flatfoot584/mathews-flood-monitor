"""Deterministic offline replay of the whole ingest pipeline (main()) for snapshot tests.

Inputs are a recorded set of upstream API responses (tests/fixtures/ingest/api/*.json.gz, the
pipeline's own fetch cache from a real run at 2026-10-18 05:28 UTC). The network is blocked, so
fetch_json serves them through its normal cache path, which exercises every fetch_* parser. The
clock is frozen. Outputs are written to a temp directory and returned as canonical bytes.
"""
import gzip
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import urllib.error

import ingest_realtime as ingest
import runtime_safety

FIXTURES = Path(__file__).resolve().parent / 'fixtures' / 'ingest'
FROZEN_NOW = datetime(2026, 10, 18, 5, 30, 0, tzinfo=timezone.utc)
OUTPUTS = ('latest_status.json', 'realtime_recent_observations.csv', 'forecast_48h.csv',
           'archive_hourly_observations.csv', 'issued_forecast_archive.csv', 'models/live_verification.json')


def _frozen():
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return FROZEN_NOW.astimezone(tz) if tz else FROZEN_NOW.replace(tzinfo=None)
    return Frozen


def _no_network(*args, **kwargs):
    raise urllib.error.URLError('network disabled in replay')


def canonical(name, data):
    """JSON outputs are compared key-sorted (concurrent fetches fill source_health in any order)."""
    if name.endswith('.json'):
        return json.dumps(json.loads(data), sort_keys=True, indent=1, ensure_ascii=False).encode('utf-8')
    return data


def run_replay():
    """Run ingest_realtime.main() against the recorded inputs; return {output name: canonical bytes}."""
    clock = _frozen()
    original_cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        cache = work / 'cache'
        cache.mkdir()
        for gz in sorted((FIXTURES / 'api').glob('*.json.gz')):
            (cache / gz.name[:-3]).write_bytes(gzip.decompress(gz.read_bytes()))
        shutil.copy(FIXTURES / 'seed_archive.csv', work / 'archive_hourly_observations.csv')
        ingest.SOURCE_HEALTH.clear()
        ingest.FORECAST_ISSUED_AT = None
        os.chdir(work)
        try:
            with patch.dict(os.environ, {'FLOOD_CACHE_DIR': str(cache)}), \
                 patch.object(ingest, 'datetime', clock), \
                 patch.object(runtime_safety, 'datetime', clock), \
                 patch('urllib.request.urlopen', _no_network), \
                 patch('time.sleep', lambda *_: None), \
                 patch.object(sys, 'argv', ['ingest_realtime.py', '--quiet']):
                ingest.main()
            return {name: canonical(name, (work / name).read_bytes()) for name in OUTPUTS}
        finally:
            os.chdir(original_cwd)
