"""Physical direction contracts, model limits, validation and input preservation."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from satval_input_generator.antenna import AntennaConfig, RFPointing, angular_loss_db, parse_antenna, separation_deg, validate_antennas
from satval_input_generator.contacts import eval_ground_flags, eval_rogue_flags
from satval_input_generator.orbit_engine import OrbitEngine
from satval_input_generator.scenario import load_scenario
from satval_input_generator.utils import iter_times
from satval_project import import_project
from satval_web.editor import edit
from satval_web.templates import space_example

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def engine():
    return OrbitEngine()


@pytest.fixture
def sc():
    return load_scenario(ROOT / 'tests/fixtures/legacy/e01_rf_replay_from_scratch/scenario.yaml')


def test_pattern_half_power_continuity_and_finite_off_axis():
    cfg = AntennaConfig('nadir')
    assert angular_loss_db(0, cfg) == 0
    assert angular_loss_db(15, cfg) == 3
    assert angular_loss_db(30, cfg) == 12
    assert angular_loss_db(180, cfg) == 30
    assert angular_loss_db(15.001, cfg) == pytest.approx(3.0004000133)
    assert separation_deg([1, 0, 0], [0, 1, 0]) == 90
    assert separation_deg([1, 0, 0], [-1, 0, 0]) == 180
    with pytest.raises(ValueError):
        separation_deg([0, 0, 0], [1, 0, 0])


@pytest.mark.parametrize('raw,satellite', [
    ({'mode':'nadir'}, False), ({'mode':'automatic'}, True),
    ({'mode':'target'}, True), ({'mode':'target','target_id':[]}, True),
    ({'mode':'nadir','beamwidth_deg':0}, True),
    ({'mode':'nadir','beamwidth_deg':181}, True),
    ({'mode':'nadir','beamwidth_deg':True}, True),
    ({'mode':'nadir','beamwidth_deg':float('nan')}, True),
    ({'mode':'nadir','max_loss_db':float('inf')}, True),
    ({'mode':'nadir','max_loss_db':2}, True),
    ({'mode':'nadir','gain_pattern':'unsupported'}, True), ([], True),
    ({'beamwidth_deg':30}, True), ({'mode':[]}, True),
])
def test_invalid_config_never_silently_disables_pointing(raw, satellite):
    with pytest.raises(ValueError, match='rf.antenna'):
        parse_antenna(raw, satellite=satellite)


def test_missing_self_target_or_position_rejected(sc):
    entities = [sc.att, sc.gs, *sc.sats]
    for target in ('deleted', sc.gs.id):
        sc.gs.antenna = AntennaConfig('target', target)
        with pytest.raises(ValueError):
            validate_antennas(entities)
    sc.gs.antenna = AntennaConfig('target', sc.att.id)
    sc.att.lat = None
    with pytest.raises(ValueError, match=sc.att.id):
        validate_antennas(entities)


def test_target_is_fixed_independent_of_evaluated_peer(sc, engine):
    sat = sc.sats[0]
    sc.gs.antenna = AntennaConfig('target', sat.id)
    p = RFPointing(sc, engine)
    date = engine.from_datetime(sc.time.start)
    on_axis = p.endpoint_loss(sc.gs.id, sat.id, date)
    off_axis = p.endpoint_loss(sc.gs.id, sc.att.id, date)
    assert on_axis[0] == pytest.approx(0, abs=1e-20)
    assert off_axis[1] > 1 and off_axis[0] > 0
    # Ground ITRF->GCRF transforms and distances agree with Orekit tracking.
    site = engine.ground_site(sc.gs.lat, sc.gs.lon, sc.gs.alt_m)
    distance = np.linalg.norm(p.position(sat.id, date) - p.position(sc.gs.id, date))
    assert distance == pytest.approx(p.satellite(sat.id).look_angles(site, date).range_km, abs=1e-8)


def test_orekit_nadir_matches_ellipsoid_subpoint(sc, engine):
    sat = sc.sats[0]
    sat.antenna = AntennaConfig('nadir')
    p = RFPointing(sc, engine)
    date = engine.from_datetime(sc.time.start)
    sky = p.satellite(sat.id)
    geodetic = engine.earth.transform(sky.pv(date).getPosition(), engine.inertial, date)
    subpoint = engine.J('org.orekit.bodies.GeodeticPoint')(geodetic.getLatitude(), geodetic.getLongitude(), 0.)
    ground = engine.earth.transform(subpoint)
    point = engine.terrestrial.getTransformTo(engine.inertial, date).transformPosition(ground)
    vector = np.array([point.getX(), point.getY(), point.getZ()]) / 1000 - p.position(sat.id, date)
    assert separation_deg(vector, p.boresight(sat.id, date)) < 1e-7


def test_tx_and_rx_loss_add_and_sidelobes_can_still_pass(sc, engine):
    sat = sc.sats[0]
    sc.att.antenna = AntennaConfig('target', sc.gs.id)
    sat.antenna = AntennaConfig('target', sc.gs.id)
    p = RFPointing(sc, engine)
    date = engine.from_datetime(sc.time.start)
    tx, _ = p.endpoint_loss(sc.att.id, sat.id, date)
    rx, _ = p.endpoint_loss(sat.id, sc.att.id, date)
    assert tx > 0 and rx > 0
    assert p.apply(sc.att.id, sat.id, date, 10, 0, True, 'uplink') == pytest.approx(10-tx-rx)
    row = p.report()['links'][0]
    assert row['blocked_by_pointing_samples'] == 1
    # No main-beam Boolean gate: sufficient received power still passes.
    assert p.apply(sc.att.id, sat.id, date, 100, 0, True, 'uplink') >= 3
    # Visibility/frequency ineligibility does not count as pointing blockage.
    count = row['evaluated_samples']
    assert p.apply(sc.att.id, sat.id, date, 10, 0, False, 'downlink') == 10
    assert row['evaluated_samples'] == count


def test_ground_receiver_pattern_replaces_legacy_sidelobe_loss(sc, engine):
    sat = sc.sats[0]
    sky = engine.satellite(sat.tle_l1, sat.tle_l2)
    sc.gs.antenna = AntennaConfig('target', sat.id)
    def series():
        p = RFPointing(sc, engine, {sat.id: sky})
        flags = [eval_ground_flags(sc, sat, sky, engine, dt, p).att_gs
                 for dt in iter_times(sc.time.start, sc.time.end, sc.time.step_s)]
        return flags, p.report()
    sc.sidelobe_db = 0
    a = series()
    sc.sidelobe_db = 1000
    b = series()
    assert a == b  # Configured directional RX replaces, never adds fixed loss.
    assert any(row['source'] == sc.att.id and row['target'] == sc.gs.id for row in a[1]['links'])


def test_no_setting_or_explicit_none_preserves_legacy_flags(sc, engine):
    sat = sc.sats[0]
    sky = engine.satellite(sat.tle_l1, sat.tle_l2)
    p = RFPointing(sc, engine, {sat.id: sky})
    date = sc.time.start
    before = eval_ground_flags(sc, sat, sky, engine, date, p)
    sat.antenna = parse_antenna({'mode':'none'}, satellite=True)
    assert before == eval_ground_flags(sc, sat, sky, engine, date)
    assert p.report()['enabled'] is False
    assert p.report()['links'] == []


def test_all_rogue_rf_branches_use_both_endpoint_losses(engine, monkeypatch):
    sc = load_scenario(ROOT / 'tests/fixtures/legacy/e02_component_cross_sat_linked/scenario.yaml')
    sc.gs = load_scenario(ROOT / 'tests/fixtures/legacy/e01_rf_replay_from_scratch/scenario.yaml').gs
    rogue, target = sc.sats
    # Deliberately high power in a synthetic wiring test, independent of antenna realism.
    rogue.ul_tx_pw = rogue.dl_tx_pw = target.dl_tx_pw = 1e12
    rogue.ul_tx_gain = rogue.dl_tx_gain = target.dl_tx_gain = 50
    rogue.ul_tx_freq, rogue.ul_tx_bw = target.ul_rx_freq, target.ul_rx_bw
    rogue.ul_rx_freq = target.dl_tx_freq  # This branch models an RF receiver tuned to the target downlink.
    rogue.antenna = AntennaConfig('target', target.id)
    target.antenna = AntennaConfig('target', rogue.id)
    p = RFPointing(sc, engine)
    skies = [p.satellite(e.id) for e in (rogue, target)]
    # The angular computation is covered separately; inject strong off-axis loss
    # to detect an RF branch accidentally bypassing the shared TX/RX budget code.
    monkeypatch.setattr(p, 'endpoint_loss', lambda *args: (1000., 90.))
    rows = []
    for dt in iter_times(sc.time.start, sc.time.end, sc.time.step_s):
        flags = eval_rogue_flags(sc, rogue, skies[0], target, skies[1], engine, dt, p)
        rows.append(flags)
    assert all(not f.rogue_ul[0] and not f.target_dl[0] and not f.rogue_gs[0] for f in rows)
    links = p.report()['links']
    assert {(r['source'], r['target']) for r in links} == {
        (rogue.id, target.id), (target.id, rogue.id), (rogue.id, sc.gs.id)}
    assert all(r['blocked_by_pointing_samples'] > 0 and r['min_loss_db'] == 2000 for r in links)


def test_editor_export_reimport_keeps_pointing_and_unknown_future_metadata(tmp_path):
    project = space_example()
    original_static = project.static_text()
    for identifier, config in [('sat_main', {'mode':'nadir','beamwidth_deg':40,'max_loss_db':25}),
                               ('mission_gs', {'mode':'target','target_id':'sat_main'})]:
        host = next(n for n in project.graph()['nodes'] if n['id'] == identifier)
        physical = deepcopy(host['physical'])
        physical['rf']['antenna'] = config
        physical['future_operations'] = {'preserve_only': True}
        project = edit(project, {'type':'physical','id':identifier,'config':physical})
    assert not [i for i in project.validate() if i.severity == 'error']
    files = project.export_inputs(tmp_path / 'export')
    restored = import_project(files['static'], files['scenario'])
    assert restored.scenario == project.scenario
    assert restored.static_text() == original_static
    loaded = load_scenario(files['scenario'])
    assert loaded.gs.antenna == AntennaConfig('target', 'sat_main')
    assert loaded.sats[0].antenna == AntennaConfig('nadir', None, 40, 25)
    project.scenario['entities']['ground_station']['rf']['antenna']['target_id'] = 'deleted'
    assert any(i.code == 'antenna_config' for i in project.validate())
