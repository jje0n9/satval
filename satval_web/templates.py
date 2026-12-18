"""Executable teaching examples with explicit hypothetical design assumptions."""
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

from satval_project import Project, load_project
from .dfd import add_component, synchronize


def analysis_example_layout(p, name):
    """Readable placement only; all original facts/physical settings remain intact."""
    from .dfd import prepare
    prepare(p)
    if name == "e01":
        regions = {"red_team": (30, 440, 420, 390), "mission_gs": (30, 20, 420, 300), "sat_main": (760, 260, 420, 390)}
        positions = {"red_team_sdr_tx": (95, 515), "red_team_sdr_rx": (265, 660), "ttc_rf_frontend_module": (895, 390)}
    else:
        regions = {"red_team": (30, 160, 340, 470), "sat_relay": (670, 160, 570, 470), "sat_target": (1560, 160, 340, 470)}
        positions = {"red_team_sdr_tx": (85, 245), "red_team_sdr_rx": (185, 440), "relay_rf_frontend": (730, 325),
                     "relay_isl_router": (1020, 325), "target_payload_gateway": (1650, 325)}
    for asset, (x, y, width, height) in regions.items():
        p.diagram["nodes"][asset].update(x=x, y=y, width=width, height=height)
    for asset, (x, y) in positions.items():
        p.diagram["nodes"][asset].update(x=x, y=y)
    return p


def space_example():
    source = load_project(Path(__file__).resolve().parents[1] / "examples/projects/e01.satval.json")
    p = Project("우주시스템 DFD 예제", scenario=deepcopy(source.scenario))
    p.diagram["layout_version"] = 2
    for predicate, asset in (("attacker", "red_team"), ("groundStation", "mission_gs"), ("satellite", "sat_main")):
        p.add_fact(f"{predicate}({asset}).")
    p.diagram["nodes"] = {
        "red_team": {"label": "외부 공격자", "container": True, "x": -335, "y": 360, "width": 500, "height": 375},
        "operator": {"model_node": True, "kind": "external_entity", "dfd_type": "external_entity", "label": "운용자 콘솔", "x": 0, "y": 100},
        "mission_gs": {"label": "임무 지상국", "container": True, "trust_boundary": True, "x": 215, "y": 45, "width": 335, "height": 690},
        "sat_main": {"label": "위성 A", "container": True, "trust_boundary": True, "x": 650, "y": 45, "width": 665, "height": 690},
    }
    for asset, template, parent, x, y in [
        ("ground_command", "ground_command", "mission_gs", 310, 135),
        ("ground_radio", "ground_transceiver", "mission_gs", 310, 345),
        ("mission_data", "mission_database", "mission_gs", 300, 575),
        ("ttc", "radio", "sat_main", 690, 345),
        ("obc", "cdh", "sat_main", 900, 345),
        ("flight_sw", "flight_software", "sat_main", 1120, 160),
        ("boot", "bootloader", "sat_main", 1120, 355),
        ("storage", "mass_memory", "sat_main", 1115, 575),
        ("payload", "payload", "sat_main", 900, 565),
        ("adcs", "adcs", "sat_main", 690, 565),
        ("eps", "eps", "sat_main", 900, 140),
    ]:
        add_component(p, asset, template, None, parent)
        p.diagram["nodes"][asset].update(x=x, y=y)
    # Attacker-owned terminals are explicit, as required by canUseRF* rules.
    for asset, capability, x, y, label in [
        ("red_team_sdr_tx", "hasRFTransmitter", -285, 430, "공격자 SDR 송신기"),
        ("red_team_sdr_rx", "hasRFReceiver", -65, 560, "공격자 SDR 수신기"),
    ]:
        p.add_fact(f"componentOf({asset}, red_team).")
        p.add_fact(f"{capability}({asset}).")
        p.diagram["nodes"][asset] = {"label": label, "dfd_type": "process", "x": x, "y": y}
    p.diagram["boundaries"] = [{"id": "flight_domain", "label": "비행 SW 실행 영역", "x": 1085, "y": 105,
                                  "width": 225, "height": 415, "members": []}]
    assumptions = []
    for source, target, label, medium, protocol, port, reason in [
        ("operator", "ground_command", "운용 명령", "network_access", "tcp", 443,
         "운용자의 브라우저 콘솔이 지상 명령 API에 HTTPS(TCP 443)로 접근하는 가정입니다. 사람 자체의 네트워크 포트를 뜻하지 않습니다."),
        ("ground_command", "ground_radio", "명령 프레임", "network_access", "tcp", 5001,
         "지상 명령 서버가 별도 송수신 장비의 프레임 전달 서비스(TCP 5001)에 접근한다고 가정합니다. 5001은 예시 전용 포트입니다."),
        ("ground_radio", "mission_data", "텔레메트리 기록", "network_access", "tcp", 5432,
         "수신 장비가 임무 PostgreSQL 데이터베이스(TCP 5432)에 텔레메트리를 기록하는 가정입니다. SatVAL 자체의 저장 DB와는 별개입니다."),
        ("ground_radio", "ttc", "명령 업링크", "rf", "", 0,
         "지상 송신기에서 위성 TT&C 수신기로 향하는 RF 흐름입니다. 실제 가용성은 단말 속성·궤도·시간·RF 조건으로 계산합니다."),
        ("ttc", "ground_radio", "텔레메트리 다운링크", "rf", "", 0,
         "위성 TT&C 송신기에서 지상 수신기로 향하는 RF 흐름입니다. 업링크와 반대 방향을 별도로 계산합니다."),
        ("ttc", "obc", "수신 명령", "internal_bus", "can", 0,
         "TT&C 프런트엔드가 OBC에 명령을 전달하는 방향성 CAN 인터페이스를 가정합니다. 이 연결만으로 값 변경 권한이 생기지는 않습니다."),
        ("obc", "flight_sw", "제어 요청", "data_flow", "", 0,
         "OBC와 그 안에서 실행되는 소프트웨어 사이의 논리적 호출입니다. 별도 장비 사이의 물리 버스로 단정하지 않고 Data flow로 보존합니다."),
        ("boot", "flight_sw", "실행 이미지", "data_flow", "", 0,
         "부트로더가 비행 소프트웨어 이미지를 전달·실행하는 논리적 흐름입니다. 네트워크 접근이나 임의 코드 실행 권한으로 바꾸지 않습니다."),
        ("storage", "boot", "부트 이미지", "internal_bus", "spi", 0,
         "부트로더가 SPI 저장장치에서 이미지를 읽는 가정입니다. 선은 이미지 데이터 방향이며 저장장치 쓰기 권한을 뜻하지 않습니다."),
        ("payload", "storage", "임무 데이터", "internal_bus", "spacewire", 0,
         "탑재체가 대용량 임무 데이터를 SpaceWire 저장 인터페이스로 전달하는 가정입니다."),
        ("adcs", "obc", "자세 상태", "internal_bus", "can", 0,
         "자세 결정·제어 장치가 OBC에 상태를 전달하는 CAN 인터페이스를 가정합니다. 반대 방향의 제어 권한은 추가하지 않습니다."),
        ("eps", "obc", "전력 상태", "internal_bus", "can", 0,
         "전력 제어 장치가 OBC에 전력 상태를 전달하는 CAN 인터페이스를 가정합니다. 전력 조작 권한은 추가하지 않습니다."),
    ]:
        if medium in {"network_access", "internal_bus"}:
            sid = p.add_flow(source, target, medium, protocol=protocol, port=port)
            p.diagram.setdefault("flow_metadata", {})[sid] = {"label": label}
        else:
            p.diagram.setdefault("flows", []).append({"id": "f_" + uuid4().hex, "source": source, "target": target,
                "kind": medium, "label": label, "arguments": [], "origin": "design"})
        assumptions.append(dict(source=source, target=target, label=label, reason=reason))
    # No attack conclusions or pre-compromised nodes are asserted. The engine
    # must derive the foothold, interface permission and final effect.
    for fact in [
        "networkServiceInfo(ground_command, mission_api, tcp, 443, operator_role).",
        "networkServiceInfo(ground_radio, frame_ingest, tcp, 5001, radio_role).",
        "networkServiceInfo(mission_data, telemetry_db, tcp, 5432, telemetry_writer).",
        "osintAvailable(sat_main).",
        "reconSourceAvailable(sat_main, open_source, rf_link).",
        "reconSourceAvailable(sat_main, open_source, command).",
        "providesTelemetry(ttc).",
        "spaceProtocolInfo(ttc, uplink, ttc_tc_main, ccsds_tc, plain).",
        "spaceProtocolInfo(ttc, downlink, ttc_tm_main, ccsds_tm, plain).",
        "networkServiceInfo(ttc, ttc_tc_main, rf, 0, radio_fw).",
        "protocolAuthService(ttc, uplink, ccsds_tc, disabled).",
        "protocolConfService(ttc, downlink, ccsds_tm, disabled).",
        "vulExists(ttc, example_tc_parser_rce, ttc_tc_main, remoteExploit, execCode).",
        "busOriginValidationWeak(obc).",
        "interfacePermission(ttc, obc, modify_values).",
    ]:
        p.add_fact(fact)
    p.set_entry("red_team")
    p.set_target("obc", goals=["modifyOnBoardValues(red_team, obc)"])
    p.extensions["example_note"] = "가상의 통신·보안 가정을 명시한 실행 가능한 교육용 예제입니다. 실제 위성의 설계나 취약점을 주장하지 않습니다. 궤도·RF 값은 기존 e01 예제를 재사용합니다."
    p.extensions["connection_assumptions"] = assumptions
    p.extensions["security_assumptions"] = [
        "공격자가 자신의 SDR 송수신기를 운용하고, 위성 RF·명령 정보가 공개 자료로 제공된다고 가정합니다.",
        "TT&C 명령 인증 및 다운링크 기밀 보호가 비활성이고, RF 명령 파서에 가상의 원격 코드 실행 결함(example_tc_parser_rce)이 있다고 가정합니다. 실제 CVE가 아닙니다.",
        "OBC의 내부 버스 출처 검증이 약하며, TT&C→OBC 인터페이스가 modify_values 작업을 허용한다고 명시합니다. 일반 연결선만으로 이 권한을 추정하지 않습니다.",
        "공격 목표는 OBC 값 변경입니다. 논리적 소프트웨어 흐름 두 개는 통신 접근 사실로 변환하지 않으며, 모든 구성요소의 모든 위협을 분석한 결과는 아닙니다.",
    ]
    synchronize(p)
    return p
