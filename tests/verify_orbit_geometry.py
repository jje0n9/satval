"""Independent Skyfield reference comparisons; not a production backend."""
from datetime import timedelta
import json
from pathlib import Path

import numpy as np
from skyfield.api import EarthSatellite, load, wgs84
import sgp4
from sgp4.api import jday

from satval_input_generator.orbit_engine import OrbitEngine
from satval_input_generator.scenario import load_scenario
from satval_input_generator.utils import iter_times

ROOT = Path(__file__).resolve().parents[1]


def reference_tles():
    # Vallado SGP4 verification set distributed with python-sgp4.
    lines = (Path(sgp4.__file__).parent/'SGP4-VER.TLE').read_text().splitlines()
    return {line[2:7]: (line[:69], lines[i+1][:69]) for i,line in enumerate(lines) if line.startswith('1 ')}


def compare_case(engine, name, l1, l2, times, site=(37.5665,126.978,50.0)):
    ts = load.timescale()
    ref = EarthSatellite(l1, l2, name, ts)
    sf_times = ts.from_datetimes(times)
    actual = engine.satellite(l1,l2,name)
    dates = engine.from_datetimes(times)
    positions = actual.positions_km(dates)
    velocities = np.column_stack([actual.velocity_km_s(date) for date in dates])
    sf_state = ref.at(sf_times)
    sf_alt, sf_az, sf_range = (ref-wgs84.latlon(site[0],site[1],elevation_m=site[2])).at(sf_times).altaz()
    observer = engine.ground_site(*site)
    look = [actual.look_angles(observer,date) for date in dates]
    angles = np.array([[v.elevation_deg,v.azimuth_deg,v.range_km] for v in look])
    differences = dict(position_m=float(np.max(np.linalg.norm(positions-sf_state.position.km,axis=0)))*1000,
                       velocity_m_s=float(np.max(np.linalg.norm(velocities-sf_state.velocity.km_per_s,axis=0)))*1000,
                       elevation_deg=float(np.max(np.abs(angles[:,0]-sf_alt.degrees))),
                       azimuth_deg=float(np.max(np.abs((angles[:,1]-sf_az.degrees+180)%360-180))),
                       range_m=float(np.max(np.abs(angles[:,2]-sf_range.km)))*1000)
    # Separate propagator agreement (TEME) from GCRF / Earth-frame transforms.
    native_deltas=[]
    for dt,date in zip(times,dates):
        jd,fr=jday(dt.year,dt.month,dt.day,dt.hour,dt.minute,dt.second+dt.microsecond/1e6)
        error,r,v=ref.model.sgp4(jd,fr)
        assert error==0
        pv=actual.propagator.getPVCoordinates(date,engine.frames.getTEME())
        native_deltas.append(np.linalg.norm(actual._xyz(pv.getPosition())-np.array(r))*1000)
    return dict(case=name, samples=len(times), propagator=actual.propagator.getClass().getSimpleName(),
                max_difference=differences, max_teme_position_difference_m=max(native_deltas))


def run():
    engine = OrbitEngine()
    ts = load.timescale()
    results = []
    for identifier in ('00005','04632','08195'):
        l1,l2 = reference_tles()[identifier]
        epoch = EarthSatellite(l1,l2,identifier,ts).epoch.utc_datetime()
        times = [epoch+timedelta(minutes=i) for i in range(0,1441,10)]
        results.append(compare_case(engine,identifier,l1,l2,times))
    for name in ('e01_rf_replay_from_scratch','e02_component_cross_sat_linked','space_dfd'):
        scenario=load_scenario(ROOT/'examples/output/orekit_migration/baseline'/name/'inputs/scenario.yaml')
        times=iter_times(scenario.time.start,scenario.time.end,scenario.time.step_s)
        for sat in scenario.sats:
            results.append(compare_case(engine,name+'/'+sat.id,sat.tle_l1,sat.tle_l2,times))
    # Engineering regression bounds, not claims of absolute orbit accuracy.
    bounds=dict(position_m=50.0,velocity_m_s=.05,elevation_deg=.01,azimuth_deg=.02,range_m=100.0)
    passed=all(item['max_difference'][key] <= bound for item in results for key,bound in bounds.items())
    report=dict(passed=passed, reference='Skyfield 1.55; bundled time data; no polar-motion table installed',
                note='GCRF vs Skyfield GCRS representation and Earth orientation conventions can differ; these bounds do not validate real orbit truth.',
                bounds=bounds,orbit_engine=engine.identity,cases=results)
    path=ROOT/'examples/output/orekit_migration/geometry.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))
    assert passed, 'Numerical differences exceed predeclared regression bounds'


if __name__=='__main__':
    run()
