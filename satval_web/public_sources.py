"""Explicit public information about a satellite, backed by static.P facts."""
from satval_project.prolog import Fact


GROUPS = [
    {"label": "설계", "items": {
        "software_design": "소프트웨어 설계", "firmware": "펌웨어 정보",
        "crypto": "암호 알고리즘 설계", "data_bus": "데이터 버스 설계",
        "thermal": "열제어 시스템 설계", "maneuver_control": "기동·제어 설계",
        "payload": "탑재체 설계", "power": "전력 시스템 설계", "fault_management": "고장관리 설계",
    }},
    {"label": "위성 기본 정보", "items": {
        "descriptor_identifiers": "위성 식별 정보", "descriptor_organization": "관련 조직 정보",
        "descriptor_operations": "운용 개요",
    }},
    {"label": "통신", "items": {"mission": "임무 전용 채널을 식별할 수 있는 공개 기록"},
     "advanced": {"rf_equipment": "공개 장비 사양", "rf_link": "공개 RF 링크 특성", "command": "공개 명령 세부사항"}},
    {"label": "발사", "items": {"launch_info": "발사 정보"}},
    {"label": "비행 SW 개발", "items": {
        "fsw_dev_environment": "개발 환경 자료", "fsw_security_testing_tools": "보안 시험 도구 자료",
    }},
    {"label": "위성 상태", "items": {"safe_mode": "현재 안전 모드의 징후를 알리는 공개 공지"}},
    {"label": "공급망", "items": {"business_relationships": "공개된 공급업체·계약·협력 관계"}},
    {"label": "임무 운용", "items": {
        "mission_conops": "임무 목적·운용 개념", "mission_constraints": "자세·열·전력 등 운용 제약",
        "mission_workload_schedule": "업무 집중·운용 여유 감소 기간을 식별할 수 있는 일정 자료",
    }},
]
KINDS = {kind for group in GROUPS for section in ("items", "advanced") for kind in group.get(section, {})}


def public_source(fact):
    if fact.signature == "reconSourceAvailable/3":
        # Legal single-quoted atoms in legacy files denote the same Prolog atoms.
        satellite, source, kind = (
            arg[1:-1] if arg.startswith("'") and arg.endswith("'") else arg for arg in fact.arguments
        )
        if source == "open_source" and kind in KINDS:
            return satellite, kind
    return None


def set_public_source(project, satellite, kind, enabled):
    if not isinstance(kind, str) or kind not in KINDS or type(enabled) is not bool:
        raise ValueError("공개 자료 항목과 선택 여부를 확인하세요.")
    matches = [s for s in project.facts if public_source(s.fact) == (satellite, kind)]
    if enabled and not matches:
        project.add_fact(Fact("reconSourceAvailable", [satellite, "open_source", kind]).render() + ".")
    for statement in (matches[1:] if enabled else matches):
        project.remove_fact(statement.id)
