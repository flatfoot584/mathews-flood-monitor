"""Zone definitions: the site-specific facts the flood engine needs, kept as data instead of code.

A zone is one community/area with its own water-level reference, datum offset, terrain inverts and
depth coefficients (zones/<name>.json). micro_topography evaluates a stage against a zone.

Calibration status is a safety property, not decoration:
  calibrated -- the zone has independent ground truth; depth in inches may be shown.
  screening  -- terrain-only; the engine reports "likely affected" and NEVER a depth.

Validation here is deliberately strict (a bad zone file must fail loudly at load, never produce
plausible-looking wrong depths). Phase 1 of the countywide expansion (private/plans) introduced this module.
"""
import json
import math
from pathlib import Path

ZONES_DIR = Path(__file__).resolve().parent / 'zones'
DEFAULT_ZONE_ID = 'blackwater'
SCHEMA_VERSION = 1
CALIBRATION_STATUSES = ('calibrated', 'screening')
# NAVD88 inverts in a zone file must agree with MLLW inverts + the gauge datum offset to this tolerance (ft).
DATUM_CONSISTENCY_TOLERANCE_FT = 0.011


class ZoneError(ValueError):
    """The zone file is missing something or internally inconsistent."""


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ZoneError(f'{label}: expected a finite number, got {value!r}')
    return value


def _require(mapping, keys, label):
    if not isinstance(mapping, dict):
        raise ZoneError(f'{label}: expected an object')
    for key in keys:
        if key not in mapping:
            raise ZoneError(f'{label}: missing required key {key!r}')


class Zone:
    """Validated, read-only view of one zone file. Profile dicts are returned as stored (key order preserved)."""

    def __init__(self, data):
        self.data = data
        _require(data, ('schema_version', 'zone_id', 'community_name', 'calibration', 'benchmark', 'water_reference',
                        'model', 'sectors', 'sector_behavior', 'streets'), 'zone')
        if data['schema_version'] != SCHEMA_VERSION:
            raise ZoneError(f'zone: unsupported schema_version {data["schema_version"]!r} (expected {SCHEMA_VERSION})')
        self.zone_id = data['zone_id']
        self.community_name = data['community_name']

        calibration = data['calibration']
        _require(calibration, ('status',), 'calibration')
        self.calibration_status = calibration['status']
        if self.calibration_status not in CALIBRATION_STATUSES:
            raise ZoneError(f'calibration.status: {self.calibration_status!r} not one of {CALIBRATION_STATUSES}')
        if self.calibrated:
            _require(calibration, ('evidence',), 'calibration')
            _require(calibration['evidence'], ('as_of', 'depth_observations', 'independent_events', 'validation'),
                     'calibration.evidence')

        _require(data['benchmark'], ('lat', 'lon', 'location'), 'benchmark')
        self.benchmark_lat = _number(data['benchmark']['lat'], 'benchmark.lat')
        self.benchmark_lon = _number(data['benchmark']['lon'], 'benchmark.lon')
        self.benchmark_location = data['benchmark']['location']

        _require(data['water_reference'], ('gauge', 'datum_offset_navd88_minus_mllw_ft'), 'water_reference')
        self.gauge = data['water_reference']['gauge']
        self.datum_offset_navd88_minus_mllw_ft = _number(
            data['water_reference']['datum_offset_navd88_minus_mllw_ft'], 'water_reference.datum_offset_navd88_minus_mllw_ft')

        model = data['model']
        _require(model, ('flood_stage_threshold_ft', 'surface_depth_slope_in_per_ft', 'backwater', 'passability_depth_in'), 'model')
        self.flood_stage_threshold_ft = _number(model['flood_stage_threshold_ft'], 'model.flood_stage_threshold_ft')
        self.surface_depth_slope_in_per_ft = _number(model['surface_depth_slope_in_per_ft'], 'model.surface_depth_slope_in_per_ft')
        _require(model['backwater'], ('onset_ft', 'full_ft', 'pluvial_concentration'), 'model.backwater')
        self.backwater_onset_ft = _number(model['backwater']['onset_ft'], 'model.backwater.onset_ft')
        self.backwater_full_ft = _number(model['backwater']['full_ft'], 'model.backwater.full_ft')
        self.pluvial_concentration = _number(model['backwater']['pluvial_concentration'], 'model.backwater.pluvial_concentration')
        if not self.backwater_onset_ft < self.backwater_full_ft:
            raise ZoneError('model.backwater: onset_ft must be below full_ft')
        _require(model['passability_depth_in'], ('yellow_below', 'orange_below'), 'model.passability_depth_in')
        self.yellow_below_in = _number(model['passability_depth_in']['yellow_below'], 'model.passability_depth_in.yellow_below')
        self.orange_below_in = _number(model['passability_depth_in']['orange_below'], 'model.passability_depth_in.orange_below')
        if not 0 < self.yellow_below_in < self.orange_below_in:
            raise ZoneError('model.passability_depth_in: need 0 < yellow_below < orange_below')

        regression = model.get('benchmark_depth_regression')
        if regression is None:
            if self.calibrated:
                raise ZoneError('model.benchmark_depth_regression is required for a calibrated zone')
            self.benchmark_slope_in_per_ft = self.benchmark_intercept_in = None
        else:
            _require(regression, ('slope_in_per_ft', 'intercept_in'), 'model.benchmark_depth_regression')
            self.benchmark_slope_in_per_ft = _number(regression['slope_in_per_ft'], 'regression.slope_in_per_ft')
            self.benchmark_intercept_in = _number(regression['intercept_in'], 'regression.intercept_in')

        self.sectors = self._validate_sectors(data['sectors'])
        self.sector_behavior = self._validate_behavior(data['sector_behavior'])
        self.streets = self._validate_streets(data['streets'])

    @property
    def calibrated(self):
        return self.calibration_status == 'calibrated'

    @property
    def route_sector_keys(self):
        return [key for key, behavior in self.sector_behavior.items() if behavior['route']]

    def _validate_sectors(self, sectors):
        if not isinstance(sectors, dict) or not sectors:
            raise ZoneError('sectors: expected a non-empty object')
        previous = None
        for key, sector in sectors.items():
            _require(sector, ('name', 'invert_mllw_ft', 'bank_mllw_ft', 'description'), f'sectors.{key}')
            invert = _number(sector['invert_mllw_ft'], f'sectors.{key}.invert_mllw_ft')
            bank = _number(sector['bank_mllw_ft'], f'sectors.{key}.bank_mllw_ft')
            if not invert < bank:
                raise ZoneError(f'sectors.{key}: invert_mllw_ft must be below bank_mllw_ft')
            if previous is not None and invert < previous:
                raise ZoneError(f'sectors.{key}: sectors must be listed from lowest to highest invert')
            previous = invert
        return sectors

    def _validate_behavior(self, behavior):
        if list(behavior) != list(self.sectors):
            raise ZoneError('sector_behavior: must list exactly the sectors, in the same order')
        for key, item in behavior.items():
            _require(item, ('pluvial_ponding_status', 'route'), f'sector_behavior.{key}')
            if not isinstance(item['route'], bool):
                raise ZoneError(f'sector_behavior.{key}.route: expected true/false')
        if not any(item['route'] for item in behavior.values()):
            raise ZoneError('sector_behavior: at least one sector must be a route sector')
        return behavior

    def _validate_streets(self, streets):
        if not isinstance(streets, dict) or not streets:
            raise ZoneError('streets: expected a non-empty object')
        for name, street in streets.items():
            _require(street, ('invert_mllw_ft', 'invert_navd88_ft', 'high_mllw_ft', 'description'), f'streets.{name}')
            mllw = _number(street['invert_mllw_ft'], f'streets.{name}.invert_mllw_ft')
            navd = _number(street['invert_navd88_ft'], f'streets.{name}.invert_navd88_ft')
            high = _number(street['high_mllw_ft'], f'streets.{name}.high_mllw_ft')
            if mllw > high:
                raise ZoneError(f'streets.{name}: invert_mllw_ft is above high_mllw_ft')
            expected = mllw + self.datum_offset_navd88_minus_mllw_ft
            if abs(navd - expected) > DATUM_CONSISTENCY_TOLERANCE_FT:
                raise ZoneError(f'streets.{name}: invert_navd88_ft {navd} disagrees with invert_mllw_ft + datum offset ({expected:.2f})')
        return streets


def load_zone(path):
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError) as error:
        raise ZoneError(f'{path}: cannot read zone file ({error})') from error
    try:
        return Zone(data)
    except ZoneError as error:
        raise ZoneError(f'{path.name}: {error}') from error


_CACHE = {}


def default_zone():
    """The Blackwater zone (cached). Loaded once at import by micro_topography and ingestion.physics."""
    if DEFAULT_ZONE_ID not in _CACHE:
        _CACHE[DEFAULT_ZONE_ID] = load_zone(ZONES_DIR / f'{DEFAULT_ZONE_ID}.json')
    return _CACHE[DEFAULT_ZONE_ID]
