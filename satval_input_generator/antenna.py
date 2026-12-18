"""Optional common RF antenna model, independent of mission operating policies.

The capped quadratic dB pattern is an explicitly assumed, axisymmetric pattern,
not an Orekit antenna model or a measured equipment pattern. HPBW is full width.
All RF radios on a host share this pointing law and normalized pattern; their
existing peak gains remain separate. ISL geometry is intentionally unaffected.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache
import math

import numpy as np
from .constants import REQUIRED_MARGIN_DB


@dataclass(frozen=True)
class AntennaConfig:
    mode: str
    target_id: str | None = None
    beamwidth_deg: float = 30.0
    max_loss_db: float = 30.0


def parse_antenna(raw, *, satellite=False):
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("rf.antenna: 안테나 설정은 객체여야 합니다.")
    unknown = set(raw) - {"mode", "target_id", "beamwidth_deg", "max_loss_db"}
    if unknown:
        raise ValueError(f"rf.antenna: 지원하지 않는 필드 {sorted(unknown)}")
    mode = raw.get("mode")
    if not isinstance(mode, str) or mode not in {"none", "nadir", "target"}:
        raise ValueError("rf.antenna.mode: none, nadir, target 중 선택하세요.")
    if mode == "none":
        return None
    if mode == "nadir" and not satellite:
        raise ValueError("rf.antenna: 지구 아래 방향(nadir)은 위성에서만 사용할 수 있습니다.")
    target = raw.get("target_id")
    if mode == "target" and (not isinstance(target, str) or not target.strip()):
        raise ValueError("rf.antenna.target_id: 추적할 위성·지상국·공격자를 선택하세요.")
    try:
        if any(isinstance(raw.get(k), bool) for k in ("beamwidth_deg", "max_loss_db")):
            raise ValueError()
        width, loss = float(raw.get("beamwidth_deg", 30)), float(raw.get("max_loss_db", 30))
    except (ValueError, TypeError):
        raise ValueError("rf.antenna: 빔 폭과 최대 감쇠는 숫자여야 합니다.") from None
    if not math.isfinite(width) or not 0 < width <= 180:
        raise ValueError("rf.antenna.beamwidth_deg: 빔 폭은 0 초과 180도 이하여야 합니다.")
    if not math.isfinite(loss) or not 3 <= loss <= 120:
        raise ValueError("rf.antenna.max_loss_db: 최대 감쇠는 3~120 dB여야 합니다.")
    return AntennaConfig(mode, target if mode == "target" else None, width, loss)


def validate_antennas(entities):
    """Validate references without starting Java; incomplete legacy drafts remain valid."""
    by_id = {entity.id: entity for entity in entities}
    for entity in entities:
        config = entity.antenna
        if config is None:
            continue
        needed = [entity]
        if config.mode == "target":
            if config.target_id == entity.id or config.target_id not in by_id:
                raise ValueError(f"{entity.id}: 안테나 추적 대상 {config.target_id!r}이 없거나 자기 자신입니다.")
            needed.append(by_id[config.target_id])
        for item in needed:
            if hasattr(item, "tle_l1"):
                if not item.tle_l1 or not item.tle_l2:
                    raise ValueError(f"{item.id}: 안테나 지향 계산에 기존 TLE 두 줄이 필요합니다.")
            elif item.lat is None or item.lon is None:
                raise ValueError(f"{item.id}: 안테나 지향 계산에 기존 위도·경도가 필요합니다.")


def angular_loss_db(angle_deg, config):
    """3 dB at half the full HPBW; finite off-axis gain, never a hard beam cutoff."""
    ratio = abs(angle_deg) / config.beamwidth_deg
    if ratio >= math.sqrt(config.max_loss_db / 12.0):
        return config.max_loss_db
    return 12.0 * ratio ** 2


def separation_deg(a, b):
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if not math.isfinite(float(na + nb)) or na < 1e-12 or nb < 1e-12:
        raise ValueError("안테나 방향을 계산할 수 없습니다. 대상과의 위치가 같거나 잘못되었습니다.")
    # atan2 avoids the loss of precision of acos near boresight.
    return math.degrees(math.atan2(float(np.linalg.norm(np.cross(a / na, b / nb))),
                                   float(np.dot(a / na, b / nb))))


class RFPointing:
    def __init__(self, scenario, engine, satellites=None):
        self.engine = engine
        self.entities = {e.id: e for e in [scenario.att, *scenario.sats, *([scenario.gs] if scenario.gs else [])]}
        validate_antennas(list(self.entities.values()))
        self.satellites = dict(satellites or {})
        self.rows = {}
        self.seen = set()

    def satellite(self, identifier):
        if identifier not in self.satellites:
            e = self.entities[identifier]
            self.satellites[identifier] = self.engine.satellite(e.tle_l1, e.tle_l2, e.tle_name)
        return self.satellites[identifier]

    @lru_cache(maxsize=4096)
    def position(self, identifier, date):
        entity = self.entities[identifier]
        if hasattr(entity, "tle_l1"):
            return self.satellite(identifier).position_km(date)
        site = self.engine.ground_site(entity.lat, entity.lon, entity.alt_m or 0.0)
        transform = site.getTransformTo(self.engine.inertial, date)
        origin = self.engine.J('org.hipparchus.geometry.euclidean.threed.Vector3D').ZERO
        vector = transform.transformPosition(origin)
        return np.array([vector.getX(), vector.getY(), vector.getZ()]) / 1000

    @lru_cache(maxsize=4096)
    def boresight(self, identifier, date):
        cfg = self.entities[identifier].antenna
        if cfg.mode == "target":
            # Fixed configured target, NEVER the peer of the link under evaluation.
            return self.position(cfg.target_id, date) - self.position(identifier, date)
        sat = self.satellite(identifier)
        attitude = self.engine.J('org.orekit.attitudes.NadirPointing')(self.engine.inertial, self.engine.earth)
        rotation = attitude.getAttitude(sat.propagator, date, self.engine.inertial).getRotation()
        z = self.engine.J('org.hipparchus.geometry.euclidean.threed.Vector3D').PLUS_K
        vector = rotation.applyInverseTo(z)
        return np.array([vector.getX(), vector.getY(), vector.getZ()])

    def endpoint_loss(self, host, peer, date):
        cfg = self.entities[host].antenna
        if cfg is None:
            return 0.0, None
        angle = separation_deg(self.boresight(host, date), self.position(peer, date) - self.position(host, date))
        return angular_loss_db(angle, cfg), angle

    def apply(self, source, target, date, prx, sensitivity, eligible, channel):
        """Apply TX and RX pointing after visibility/band/range eligibility.

        Input prx uses peak gains (and legacy GS sidelobe loss only when that
        receiver has no directional model). Repeated GS checks are deduplicated.
        """
        if not eligible or not any(self.entities[x].antenna for x in (source, target)):
            return prx
        tx_loss, tx_angle = self.endpoint_loss(source, target, date)
        rx_loss, rx_angle = self.endpoint_loss(target, source, date)
        loss = tx_loss + rx_loss
        key = (source, target, channel)
        sample = (*key, date)
        if sample not in self.seen:
            self.seen.add(sample)
            row = self.rows.setdefault(key, dict(source=source, target=target, channel=channel,
                evaluated_samples=0, passed_samples=0, blocked_by_pointing_samples=0,
                min_loss_db=loss, max_loss_db=loss, min_margin_db=prx-sensitivity-loss,
                max_margin_db=prx-sensitivity-loss, tx_off_axis_deg=None, rx_off_axis_deg=None))
            row['evaluated_samples'] += 1
            row['passed_samples'] += int(prx-sensitivity-loss >= REQUIRED_MARGIN_DB)
            row['blocked_by_pointing_samples'] += int(prx-sensitivity >= REQUIRED_MARGIN_DB and prx-sensitivity-loss < REQUIRED_MARGIN_DB)
            for name, value in [('loss_db', loss), ('margin_db', prx-sensitivity-loss)]:
                row['min_'+name] = min(row['min_'+name], value)
                row['max_'+name] = max(row['max_'+name], value)
            for name, angle in [('tx_off_axis_deg', tx_angle), ('rx_off_axis_deg', rx_angle)]:
                if angle is not None:
                    old = row[name] or [angle, angle]
                    row[name] = [min(old[0], angle), max(old[1], angle)]
        return prx - loss

    def report(self):
        return dict(
            model='common_rf_capped_quadratic_v1',
            enabled=any(e.antenna for e in self.entities.values()),
            scope='RF TX/RX only; shared host antenna pointing/pattern, separate existing peak gains. ISL remains range/LOS/profile only.',
            assumptions='Ideal target tracking or Orekit NadirPointing with +Z antenna axis; 12*(angle/full_HPBW)^2 dB capped at max_loss_db. No slew limits, measured pattern, mode schedule or eclipse policy.',
            hosts=[dict(id=e.id, antenna=asdict(e.antenna) if e.antenna else None) for e in self.entities.values()],
            links=[self.rows[k] for k in sorted(self.rows)],
        )
