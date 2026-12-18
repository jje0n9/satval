"""Orbit engine contracts, independent references and cache invalidation."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import subprocess
import sys

import numpy as np
import pytest

from satval_input_generator import orekit_runtime
from satval_input_generator.orbit_engine import OrbitEngine
from satval_input_generator.orbit import sat_sat_los_clear_vec, _sat_sat_physical_intervals_from_arrays
from satval_input_generator.scenario import load_scenario
from satval_input_generator.utils import iter_times
from satval_web.templates import space_example
from tests.verify_orbit_geometry import compare_case, reference_tles

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def engine():
    return OrbitEngine()


def test_web_import_does_not_start_java():
    process = subprocess.run([sys.executable, '-c',
        'import sys; import satval_web.app; assert "jpype" not in sys.modules'], cwd=ROOT, capture_output=True, text=True)
    assert process.returncode == 0, process.stderr


@pytest.mark.parametrize('identifier,epoch,propagator', [
    ('00005',datetime(2000,6,28,tzinfo=timezone.utc),'SGP4'),
    ('04632',datetime(2004,2,1,tzinfo=timezone.utc),'DeepSDP4'),
    ('08195',datetime(2006,6,26,tzinfo=timezone.utc),'DeepSDP4')])
def test_near_deep_orbits_against_independent_reference(engine,identifier,epoch,propagator):
    l1,l2=reference_tles()[identifier]
    report=compare_case(engine,identifier,l1,l2,[epoch+timedelta(hours=i) for i in (0,1,6,12,24)])
    assert report['propagator']==propagator
    assert report['max_difference']['position_m'] < 50
    assert report['max_difference']['velocity_m_s'] < .05
    assert report['max_difference']['range_m'] < 100
    assert report['max_difference']['elevation_deg'] < .01


def test_scalar_batch_ground_units_and_timezones(engine):
    l1,l2=reference_tles()['00005']
    sat=engine.satellite(l1,l2,'test')
    dt=datetime(2000,6,28,12,tzinfo=timezone.utc)
    dates=engine.from_datetimes([dt,dt+timedelta(minutes=5)])
    assert engine.from_datetime(dt)==engine.from_datetime(dt.astimezone(timezone(timedelta(hours=9))))
    batch=sat.positions_km(dates)
    assert batch.shape==(3,2)
    np.testing.assert_array_equal(batch[:,0],sat.position_km(dates[0]))
    assert 6300 < np.linalg.norm(batch[:,0]) < 50000
    assert sat.positions_km(()).shape==(3,0)
    site=engine.ground_site(37.,127.,100.)
    angles=sat.look_angles(site,dates[0])
    assert -90 <= angles.elevation_deg <= 90 and 0 <= angles.azimuth_deg < 360
    assert angles.range_km>0
    np.testing.assert_array_equal(sat.elevations_deg(site,dates),[sat.look_angles(site,d).elevation_deg for d in dates])


def test_invalid_tle_and_uncovered_dates_fail_explicitly(engine):
    l1,l2=reference_tles()['00005']
    with pytest.raises(ValueError,match='Invalid TLE'):
        engine.satellite(l1[:-1]+str((int(l1[-1])+1)%10),l2,'bad_checksum')
    with pytest.raises(ValueError,match='UTC offset'):
        engine.from_datetime(datetime(2000,1,1))
    with pytest.raises(ValueError,match='EOP coverage'):
        engine.from_datetime(datetime(2050,1,1,tzinfo=timezone.utc))


def test_missing_corrupted_data_never_becomes_zero_contacts(tmp_path,monkeypatch):
    monkeypatch.setattr(orekit_runtime,'DATA',tmp_path)
    with pytest.raises(ValueError,match='data is missing or invalid'):
        OrbitEngine()
    (tmp_path/'orekit-data.zip').write_bytes(b'corrupt')
    (tmp_path/'orekit-data.manifest.json').write_text(json.dumps({'archive_sha256':'wrong'}))
    with pytest.raises(ValueError,match='data is missing or invalid'):
        OrbitEngine()


def test_runtime_data_changes_invalidate_preview_and_analysis(monkeypatch):
    from satval_web import physical,analysis
    project=space_example()
    before=[module.fingerprint(project) for module in (physical,analysis)]
    for index,module in enumerate((physical,analysis)):
        original=module.runtime_identity()
        monkeypatch.setattr(module,'runtime_identity',lambda: {**original,'data_sha256':'changed'})
        assert module.fingerprint(project)!=before[index]


def test_isl_range_and_earth_tangent_thresholds():
    # Equality is allowed; just inside the Earth is blocked. Scalar/vector agree.
    assert sat_sat_los_clear_vec(np.array([-100.,6371.,0]),np.array([100.,6371.,0]))
    assert not sat_sat_los_clear_vec(np.array([-100.,6370.99,0]),np.array([100.,6370.99,0]))
    sc=load_scenario(ROOT/'tests/fixtures/legacy/e02_component_cross_sat_linked/scenario.yaml')
    sc.isl.max_km=200.
    sc.isl.check_los=True
    dates=iter_times(sc.time.start,sc.time.start+timedelta(seconds=sc.time.step_s*2),sc.time.step_s)
    a=np.array([[-100.,-100.,-100.],[6371.,6371.,6370.99],[0.,0.,0.]])
    b=np.array([[100.,100.001,100.],[6371.,6371.,6370.99],[0.,0.,0.]])
    assert _sat_sat_physical_intervals_from_arrays(sc,dates,a,b)==[(dates[0],dates[0])]
