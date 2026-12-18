"""Orekit geometry adapter; public distances are km and angles are degrees.

TLE propagation is SGP4/SDP4, NOT numerical high-precision orbit determination.
Optional RF pointing is implemented separately in antenna.py. Operating modes
and eclipse policies are not implied by the default TLE propagator attitude.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
import math

import numpy as np

from .orekit_runtime import runtime_identity, start_jvm, validated_data


@dataclass(frozen=True)
class LookAngles:
    azimuth_deg: float
    elevation_deg: float
    range_km: float


class OrbitEngine:
    def __init__(self):
        archive, manifest = validated_data()
        self.J = start_jvm()
        self.context = self.J('org.orekit.data.LazyLoadedDataContext')()
        self.context.getDataProvidersManager().addProvider(
            self.J('org.orekit.data.ZipJarCrawler')(self.J('java.io.File')(str(archive))))
        self.utc = self.context.getTimeScales().getUTC()
        self.frames = self.context.getFrames()
        self.inertial = self.frames.getGCRF()
        conventions = self.J('org.orekit.utils.IERSConventions').IERS_2010
        self.terrestrial = self.frames.getITRF(conventions, True)
        self.eop = self.frames.getEOPHistory(conventions, True)
        if not self.eop.getEntries().size():
            raise ValueError('Orekit Earth orientation data is empty; cannot compute contact geometry.')
        self.earth = self.J('org.orekit.bodies.OneAxisEllipsoid')(6378137.0, 1.0/298.257223563, self.terrestrial)
        self.identity = {**runtime_identity(),
                         'java_version': self.J('java.lang.System').getProperty('java.version'),
                         'data_source': manifest['source'], 'data_commit': manifest['commit'],
                         'eop_start_utc': str(self.eop.getStartDate().toString(self.utc)),
                         'eop_end_utc': str(self.eop.getEndDate().toString(self.utc)),
                         'eop_note': 'Pinned IERS observed and predicted records; no extrapolation outside coverage.'}

    @lru_cache(maxsize=8192)
    def from_datetime(self, dt: datetime):
        if dt.tzinfo is None:
            raise ValueError('Orbit timestamps must include a UTC offset.')
        dt = dt.astimezone(timezone.utc)
        date = self.J('org.orekit.time.AbsoluteDate')(dt.year, dt.month, dt.day, dt.hour, dt.minute,
                                                     dt.second + dt.microsecond/1e6, self.utc)
        if date.compareTo(self.eop.getStartDate()) < 0 or date.compareTo(self.eop.getEndDate()) > 0:
            raise ValueError(f'Analysis time {dt.isoformat()} is outside the pinned Orekit EOP coverage '
                             f"({self.identity['eop_start_utc']} to {self.identity['eop_end_utc']}). Update and validate the data bundle.")
        return date

    def from_datetimes(self, times):
        return tuple(self.from_datetime(dt) for dt in times)

    @lru_cache(maxsize=256)
    def ground_site(self, lat, lon, elevation_m=0.0):
        lat, lon, elevation_m = float(lat), float(lon), float(elevation_m)
        if not all(math.isfinite(x) for x in (lat, lon, elevation_m)) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError('Ground coordinates must be finite WGS84 latitude/longitude and height in meters.')
        point = self.J('org.orekit.bodies.GeodeticPoint')(math.radians(lat), math.radians(lon), elevation_m)
        return self.J('org.orekit.frames.TopocentricFrame')(self.earth, point, f'{lat},{lon},{elevation_m}')

    def satellite(self, line1, line2, name=''):
        return SatelliteOrbit(self, line1, line2, name)


class SatelliteOrbit:
    def __init__(self, engine, line1, line2, name=''):
        self.engine, self.name = engine, name
        TLE = engine.J('org.orekit.propagation.analytical.tle.TLE')
        try:
            if not TLE.isFormatOK(line1, line2):
                raise ValueError('invalid line format or checksum')
            tle = TLE(line1, line2, engine.utc)
            self.propagator = engine.J('org.orekit.propagation.analytical.tle.TLEPropagator').selectExtrapolator(tle, engine.frames.getTEME())
        except Exception as exc:
            raise ValueError(f'Invalid TLE for {name!r}: {exc}') from exc

    @lru_cache(maxsize=1024)
    def pv(self, date):
        try:
            state = self.propagator.getPVCoordinates(date, self.engine.inertial)
            values = (*self._xyz(state.getPosition()), *self._xyz(state.getVelocity()))
            if not all(math.isfinite(x) for x in values):
                raise ValueError('non-finite position/velocity')
            return state
        except Exception as exc:
            raise ValueError(f'Orekit propagation failed for {self.name!r} at {date}: {exc}') from exc

    @staticmethod
    def _xyz(vector):
        return np.array([vector.getX(), vector.getY(), vector.getZ()], dtype=float)/1000.0

    def position_km(self, date):
        return self._xyz(self.pv(date).getPosition())

    def velocity_km_s(self, date):
        return self._xyz(self.pv(date).getVelocity())

    def positions_km(self, dates):
        return np.column_stack([self.position_km(date) for date in dates]) if dates else np.empty((3, 0))

    @lru_cache(maxsize=1024)
    def look_angles(self, site, date):
        tracking = site.getTrackingCoordinates(self.pv(date).getPosition(), self.engine.inertial, date)
        return LookAngles(math.degrees(tracking.getAzimuth()) % 360.0,
                          math.degrees(tracking.getElevation()), tracking.getRange()/1000.0)

    def elevations_deg(self, site, dates):
        return np.array([self.look_angles(site, date).elevation_deg for date in dates])
