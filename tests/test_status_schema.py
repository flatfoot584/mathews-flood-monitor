"""latest_status.json must keep its structure: consumers (dashboard, alerts, app work) index into it by key.

Validates the golden scenarios and a full replayed pipeline run against tests/schemas/latest_status.schema.json,
using a small validator for the JSON Schema subset the schema uses (type, required, properties,
additionalProperties-as-schema, items, enum), so CI needs no third-party package. Measurements are
nullable in the schema because outages legitimately produce nulls ("unknown" must not become dry).
The live committed file is deliberately not validated here: its content depends on current conditions.
"""
import contextlib
import copy
import io
import json
import unittest
from pathlib import Path

import ingest_replay

TESTS = Path(__file__).resolve().parent
SCHEMA = json.loads((TESTS / 'schemas' / 'latest_status.schema.json').read_text())
SCENARIOS = sorted((TESTS / 'fixtures' / 'golden').glob('*/status.json'))

_TYPES = {'object': dict, 'array': list, 'string': str, 'boolean': bool, 'null': type(None)}


def _is_type(value, name):
    if name == 'number':
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, _TYPES[name])


def validate(value, schema, path='$'):
    """Return a list of 'path: problem' strings (empty when valid)."""
    errors = []
    allowed = schema.get('type')
    if allowed is not None:
        names = allowed if isinstance(allowed, list) else [allowed]
        if not any(_is_type(value, n) for n in names):
            return [f'{path}: expected {"/".join(names)}, got {type(value).__name__}']
    if 'enum' in schema and value not in schema['enum']:
        errors.append(f'{path}: {value!r} not one of {schema["enum"]}')
    if isinstance(value, dict):
        for key in schema.get('required', []):
            if key not in value:
                errors.append(f'{path}: missing required key {key!r}')
        props = schema.get('properties', {})
        extra = schema.get('additionalProperties')
        for key, item in value.items():
            if key in props:
                errors += validate(item, props[key], f'{path}.{key}')
            elif isinstance(extra, dict):
                errors += validate(item, extra, f'{path}.{key}')
    if isinstance(value, list) and 'items' in schema:
        for i, item in enumerate(value):
            errors += validate(item, schema['items'], f'{path}[{i}]')
    return errors


def replayed_status():
    with contextlib.redirect_stderr(io.StringIO()):
        return json.loads(ingest_replay.run_replay()['latest_status.json'])


class StatusSchemaTests(unittest.TestCase):
    def test_there_are_scenarios_to_check(self):
        self.assertGreaterEqual(len(SCENARIOS), 5)

    def test_golden_scenarios_match_schema(self):
        for path in SCENARIOS:
            with self.subTest(scenario=path.parent.name):
                self.assertEqual(validate(json.loads(path.read_text()), SCHEMA), [])

    def test_replayed_pipeline_output_matches_schema(self):
        self.assertEqual(validate(replayed_status(), SCHEMA), [])

    def test_missing_key_wrong_type_and_bad_enum_are_reported(self):
        status = copy.deepcopy(json.loads(SCENARIOS[0].read_text()))
        del status['fort_monroe']
        status['current_conditions']['ware_river_stage_mllw_ft'] = '3.2'
        status['data_quality']['state'] = 'fine'
        status['forecast_hourly_timeline'][0]['risk_tier'] = True
        errors = validate(status, SCHEMA)
        joined = '\n'.join(errors)
        self.assertIn("$: missing required key 'fort_monroe'", joined)
        self.assertIn('$.current_conditions.ware_river_stage_mllw_ft: expected number/null, got str', joined)
        self.assertIn("$.data_quality.state: 'fine' not one of ['healthy', 'degraded']", joined)
        self.assertIn('$.forecast_hourly_timeline[0].risk_tier: expected number/null, got bool', joined)

    def test_sensor_outage_nulls_are_valid(self):
        status = copy.deepcopy(json.loads(SCENARIOS[0].read_text()))
        for key in ('ware_river_stage_mllw_ft', 'estimated_local_flood_depth_in', 'yorktown_wind_speed_mph'):
            status['current_conditions'][key] = None
        status['forecast_hourly_timeline'] = []
        status['fort_monroe']['elevation_navd88_ft'] = None
        self.assertEqual(validate(status, SCHEMA), [])

    def test_nested_street_and_sector_shapes_are_enforced(self):
        status = copy.deepcopy(json.loads(SCENARIOS[0].read_text()))
        street = next(iter(status['current_conditions']['community_streets']))
        del status['current_conditions']['community_streets'][street]['depth_in']
        sector = next(iter(status['current_conditions']['site_sectors']))
        status['current_conditions']['site_sectors'][sector]['status'] = 5
        joined = '\n'.join(validate(status, SCHEMA))
        self.assertIn("missing required key 'depth_in'", joined)
        self.assertIn('status: expected string, got int', joined)


if __name__ == '__main__':
    unittest.main()
