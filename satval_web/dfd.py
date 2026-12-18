"""DFD containment, spatial editing and a domain component palette.

Coordinates are absolute in saved projects. Visual parents are a projection;
trust regions never become componentOf facts. Asset containers do.
"""
from copy import deepcopy
import math

from satval_project import Project
from satval_project.prolog import Fact
from .public_sources import public_source
from . import onboard
from .storage import move_store

COMPONENTS = {
    "radio": ("TT&C 통신", "process", "명령 수신과 텔레메트리 송신을 담당하는 통신 처리 기능", ["hasRFReceiver", "hasRFTransmitter"]),
    "cdh": ("C&DH / OBC", "process", "명령 처리·데이터 관리·탑재 컴퓨터 기능", ["modifiableOnBoardValues"]),
    "flight_software": ("비행 소프트웨어", "process", "탑재 컴퓨터에서 실행되는 비행 제어 소프트웨어", ["hasOperatingSystem"]),
    "bootloader": ("부트로더", "process", "부트 이미지로부터 소프트웨어를 기동하는 기능", ["hasBootMemory", "hasBootChain"]),
    "mass_memory": ("탑재 데이터 저장소", "data_store", "임무 데이터·명령·텔레메트리를 보관하는 저장소", []),
    "payload": ("탑재체 처리", "process", "임무에 따른 센서·탑재체 데이터 처리 기능", ["payloadCommandPath"]),
    "adcs": ("자세 결정·제어", "process", "자세 센서 데이터를 처리하고 자세 제어 명령을 만드는 ADCS 기능", []),
    "eps": ("전력 제어", "process", "전력 상태 텔레메트리와 전력계 제어 명령을 처리하는 기능", ["electricalPowerSubsystem"]),
    "thermal_control": ("열 제어", "process", "온도 측정과 히터 제어 명령을 처리하는 기능", []),
    "propulsion": ("추진 제어", "process", "추진계 명령과 상태 데이터를 처리하는 기능", ["propulsionSubsystem"]),
    "isl_router": ("ISL 라우터", "process", "위성 간 링크를 통한 데이터 전달 기능", ["islEndpoint"]),
    "ground_command": ("지상 명령 처리", "process", "운용 명령 구성·검증과 위성 제어 기능", []),
    "ground_access": ("지상 접근 서비스", "process", "운용자 세션과 지상 시스템 접근을 처리하는 서비스", []),
    "ground_transceiver": ("지상 송수신 처리", "process", "지상국 업링크·다운링크 데이터 처리 기능", ["hasRFReceiver", "hasRFTransmitter"]),
    "mission_database": ("임무 데이터베이스", "data_store", "지상 명령·텔레메트리·임무 데이터를 보관하는 저장소", []),
    "user_terminal": ("사용자 단말 처리", "process", "사용자 구간의 송수신과 데이터 요청 처리 기능", []),
    "rpod": ("랑데부·근접운용 (RPOD)", "process", "상대 항법 데이터와 접근·도킹 명령을 처리하는 기능", []),
    "pnt_payload": ("항법 탑재체 (PNT)", "process", "위치·항법·시각 정보를 제공하는 탑재체 기능", []),
    "scientific_payload": ("과학 탑재체", "process", "과학 관측 명령과 센서 측정 데이터를 처리하는 기능", ["payloadCommandPath"]),
    "space_environment": ("우주 환경", "external_entity", "관측·항법 센서에 외부 입력을 제공하는 우주 환경", []),
    "ground_tracking": ("추적·거리 측정", "process", "위성 추적과 거리·도플러 측정 데이터를 처리하는 기능", []),
    "ground_payload": ("지상 탑재체 데이터 처리", "process", "수신한 탑재체 데이터를 복원·처리·배포하는 기능", []),
    "ground_mission_analysis": ("임무 계획·분석", "process", "궤도·접촉 일정·임무 계획을 분석하고 운용 일정을 만드는 기능", []),
    "file_system": ("파일 시스템", "data_store", "운영체제·응용 프로그램의 파일을 보관하는 저장소", []),
    "database": ("데이터베이스", "data_store", "구조화된 설정·운용·임무 데이터를 보관하는 저장소", []),
    "operator": ("운용자 / 사용자", "external_entity", "모델링 대상 시스템과 명령·요청·응답을 주고받는 사람", []),
    "os_process": ("OS 프로세스", "process", "시스템 호출과 입출력 요청을 처리하는 운영체제 프로세스", ["hasOperatingSystem"]),
}
HOSTS = {"satellite", "ground_station", "attacker"}


def palette():
    shared = {"bootloader", "user_terminal", "file_system", "database", "operator", "os_process"}
    return {key: {"label": label, "dfd_type": shape, "description": description,
                  "group": "shared" if key in shared else "ground" if key.startswith("ground_") or key == "mission_database" else "space"}
            for key, (label, shape, description, _) in COMPONENTS.items()}


def size(node):
    if node.get("container"):
        return node.get("width", 500), node.get("height", 360)
    return (144, 130) if node.get("dfd_type") == "process" else (154, 104)


def contains(outer, inner, padding=0):
    return (inner["x"] >= outer["x"] + padding and inner["y"] >= outer["y"] + padding
            and inner["x"] + inner["width"] <= outer["x"] + outer["width"] - padding
            and inner["y"] + inner["height"] <= outer["y"] + outer["height"] - padding)


def rectangles(p):
    result = {}
    graph = p.graph()
    parents = {n.get("parent_id") for n in graph["nodes"]}
    for node in graph["nodes"]:
        meta = p.diagram["nodes"].get(node["id"], {})
        container = bool(meta.get("container") or node["kind"] in {"satellite", "ground_station"} or node["id"] in parents)
        width, height = size({**node, **meta, "container": container})
        result[node["id"]] = {"id": node["id"], **node["position"], "width": width, "height": height,
                               "container": container, "asset": True, "kind": node["kind"],
                               "trust_boundary": meta.get("trust_boundary", container and node["kind"] != "attacker")}
    for boundary in graph["boundaries"]:
        result[boundary["id"]] = {**boundary, "container": True, "asset": False, "trust_boundary": True}
    return result


def inside_containers(rect, boxes):
    return sorted((b for b in boxes.values() if b["container"] and b["id"] != rect["id"]
                   and contains(b, rect) and (not rect["container"] or b["width"] * b["height"] > rect["width"] * rect["height"])),
                  key=lambda b: (b["width"] * b["height"], b["id"]))


def prepare(p):
    """Migrate flat editor layouts without changing any engine fact or setting."""
    if p.diagram.get("layout_version") == 2:
        return p
    nodes = {n["id"]: n for n in p.graph()["nodes"]}
    children = {asset: [n["id"] for n in nodes.values() if n.get("parent_id") == asset] for asset in nodes}
    measured = {}

    def measure(asset, seen=frozenset()):
        node = nodes[asset]
        if asset in seen:
            return (500, 360)
        meta = p.diagram["nodes"].setdefault(asset, {})
        is_group = bool(children[asset] or node["kind"] in {"satellite", "ground_station"} or meta.get("container"))
        meta["container"] = is_group
        if not is_group:
            measured[asset] = size(node)
        else:
            dims = [measure(child, seen | {asset}) for child in children[asset]]
            cols = min(2, len(dims)) or 1
            cell_w = max((d[0] for d in dims), default=144) + 64
            cell_h = max((d[1] for d in dims), default=130) + 65
            measured[asset] = (max(420, cols * cell_w + 64), max(320, math.ceil(len(dims) / cols) * cell_h + 110))
            meta.update(width=measured[asset][0], height=measured[asset][1], trust_boundary=node["kind"] != "attacker")
        return measured[asset]

    def place(asset, x, y, seen=frozenset()):
        if asset in seen:
            return
        p.diagram["nodes"][asset].update(x=x, y=y)
        dims = [measured.get(child, (144, 130)) for child in children[asset]]
        cell_w = max((d[0] for d in dims), default=144) + 64
        cell_h = max((d[1] for d in dims), default=130) + 65
        for index, child in enumerate(children[asset]):
            place(child, x + 38 + (index % 2) * cell_w, y + 92 + (index // 2) * cell_h, seen | {asset})

    x = 40
    for asset, node in nodes.items():
        if node.get("parent_id") in nodes:
            continue
        width, _ = measure(asset)
        place(asset, x, 60)
        x += width + 110
    for asset in nodes:
        if asset not in measured:
            measure(asset)
    boxes = rectangles(p)
    for boundary in p.diagram.get("boundaries", []):
        members = [boxes[m] for m in boundary.get("members", []) if m in boxes and m != boundary["id"]]
        if members:
            left, top = min(m["x"] for m in members) - 30, min(m["y"] for m in members) - 60
            boundary.update(x=left, y=top, width=max(m["x"] + m["width"] for m in members) - left + 30,
                            height=max(m["y"] + m["height"] for m in members) - top + 30)
    p.diagram["layout_version"] = 2
    p.diagram["viewport"] = {"x": 0, "y": 0, "zoom": 1}
    return p


def project_graph(p):
    graph = p.graph()
    boxes = rectangles(p)
    owners = onboard.spacecraft_owners(graph["nodes"])
    functions = {}
    for sat, comp, function, _ in onboard.function_rows(p):
        if owners.get(comp) == sat:
            functions.setdefault(comp, set()).add(function)
    public_facts = {}
    for statement in p.facts:
        source = public_source(statement.fact)
        if source:
            satellite, kind = source
            public_facts.setdefault(satellite, {})[statement.id] = kind
    for node in graph["nodes"]:
        if node["id"] in owners:
            node["onboard_functions"] = sorted(functions.get(node["id"], ()))
        if node["kind"] == "satellite":
            node["public_sources"] = public_facts.get(node["id"], {})
        meta = p.diagram["nodes"].get(node["id"], {})
        box = boxes[node["id"]]
        surrounding = inside_containers(box, boxes)
        node.update(container=box["container"], width=box["width"], height=box["height"], trust_boundary=box["trust_boundary"],
                    visual_parent_id=surrounding[0]["id"] if surrounding else None,
                    template=meta.get("template"), description=meta.get("description", ""))
    for boundary in graph["boundaries"]:
        surrounding = inside_containers(boxes[boundary["id"]], boxes)
        boundary["visual_parent_id"] = surrounding[0]["id"] if surrounding else None
        boundary["members"] = [n["id"] for n in graph["nodes"] if contains(boundary, boxes[n["id"]])]
    for flow in graph["flows"]:
        meta = p.diagram.get("flow_metadata", {}).get(flow["id"], {})
        if "route_offset" in meta:
            flow["route_offset"] = deepcopy(meta["route_offset"])
        flow.update({key: value for key, value in p.diagram.get("flow_metadata", {}).get(flow["id"], {}).items()
                     if key in {"label", "source_handle", "target_handle"} and isinstance(value, str)})
        flow["crosses_boundaries"] = [b["id"] for b in boxes.values() if b["container"] and b["trust_boundary"]
            and flow["source"] in boxes and flow["target"] in boxes
            and contains(b, boxes[flow["source"]]) != contains(b, boxes[flow["target"]])]
    return graph


def put_position(p, identifier, x, y):
    boundary = next((b for b in p.diagram.get("boundaries", []) if b["id"] == identifier), None)
    if boundary is not None:
        boundary.update(x=x, y=y)
    else:
        p.diagram["nodes"].setdefault(identifier, {}).update(x=x, y=y)


def spatial_move(p, positions):
    boxes = rectangles(p)
    moving_groups = [boxes[key] for key in positions if key in boxes and boxes[key]["container"]]
    for identifier, old in boxes.items():
        if identifier in positions:
            continue
        parents = sorted((group for group in moving_groups if contains(group, old)), key=lambda b: b["width"] * b["height"])
        if parents:
            parent = parents[0]
            new = positions[parent["id"]]
            put_position(p, identifier, old["x"] + new["x"] - parent["x"], old["y"] + new["y"] - parent["y"])
    for identifier, position in positions.items():
        if identifier in boxes:
            put_position(p, identifier, position["x"], position["y"])
    synchronize(p)


def synchronize(p):
    """A complete element inside an asset region belongs to that asset."""
    boxes = rectangles(p)
    nodes = {n["id"]: n for n in p.graph()["nodes"]}
    old_owners = onboard.spacecraft_owners(nodes.values())
    for node in nodes.values():
        if node["kind"] in HOSTS:
            continue
        parents = [box for box in inside_containers(boxes[node["id"]], boxes) if box["asset"]]
        if len(parents) > 1 and not contains(parents[1], parents[0]):
            raise ValueError("서로 겹친 자산 영역에 요소가 놓였습니다. 한 영역 안으로 옮겨 주세요.")
        parent = parents[0]["id"] if parents else None
        if parent == node.get("parent_id"):
            continue
        if "storage" in node:
            move_store(p, node, parent, {n["id"]: n for n in p.graph()["nodes"]})
        for statement in list(p.facts):
            if statement.fact.signature == "componentOf/2" and statement.fact.arguments[0] == node["id"]:
                p.remove_fact(statement.id)
        if parent and node.get("storage", {}).get("path", node["id"]) != node["id"]:
            p.diagram["nodes"][node["id"]]["storage_parent"] = parent
        elif parent:
            p.add_fact(Fact("componentOf", [node["id"], parent]).render() + ".")
        else:
            meta = p.diagram["nodes"].setdefault(node["id"], {})
            meta.update(model_node=True, kind=meta.get("dfd_type", "process"))
    onboard.move_functions(p, old_owners, onboard.spacecraft_owners(p.graph()["nodes"]))
    for boundary in p.diagram.get("boundaries", []):
        boundary["members"] = [n["id"] for n in p.graph()["nodes"] if contains(boxes[boundary["id"]], boxes[n["id"]])]


def resize(p, identifier, values):
    boxes = rectangles(p)
    if identifier not in boxes or not boxes[identifier]["container"]:
        raise ValueError("크기를 변경할 영역을 찾을 수 없습니다.")
    old = boxes[identifier]
    new = {**old, **values}
    if new["width"] < 220 or new["height"] < 180:
        raise ValueError("영역은 최소 220 × 180이어야 합니다.")
    children = [b for b in boxes.values() if b["id"] != identifier and contains(old, b)]
    if any(not contains(new, child) for child in children):
        raise ValueError("내부 요소가 경계 밖으로 나갑니다. 요소를 먼저 옮긴 뒤 경계를 줄여 주세요.")
    target = p.diagram["nodes"].setdefault(identifier, {}) if old["asset"] else next(b for b in p.diagram["boundaries"] if b["id"] == identifier)
    target.update(values)
    synchronize(p)


def add_component(p, identifier, template, label, parent=None):
    title, shape, description, capabilities = COMPONENTS[template]
    p.diagram["nodes"][identifier] = {"model_node": True, "kind": shape, "dfd_type": shape, "label": label or title,
                                      "template": template, "description": description, "x": 0, "y": 0}
    if parent:
        p.add_fact(Fact("componentOf", [identifier, parent]).render() + ".")
    for predicate in capabilities:
        p.add_fact(Fact(predicate, [identifier]).render() + ".")
    if template == "radio":
        p.add_fact(Fact("componentRole", [identifier, "ttc"]).render() + ".")
        for direction in ("uplink", "downlink"):
            p.add_fact(Fact("rfEndpoint", [identifier, direction]).render() + ".")
    function = onboard.TEMPLATE_DEFAULTS.get(template)
    if function:
        owner = onboard.spacecraft_owners(p.graph()["nodes"]).get(identifier)
        if owner:
            onboard.set_function(p, owner, identifier, function, True)
        else:
            p.diagram["nodes"][identifier]["pending_onboard_functions"] = [function]


def place_in(p, asset, container):
    boxes = rectangles(p)
    if container not in boxes or not boxes[container]["container"]:
        raise ValueError("구성요소를 담을 자산 영역을 선택해 주세요.")
    outer = boxes[container]
    occupied = [b for key, b in boxes.items() if key not in {asset, container} and contains(outer, b)]
    width, height = boxes[asset]["width"], boxes[asset]["height"]
    for y in range(80, max(81, int(outer["height"] - height - 20)), int(height + 40)):
        for x in range(30, max(31, int(outer["width"] - width - 20)), int(width + 50)):
            box = {"x": outer["x"] + x, "y": outer["y"] + y, "width": width, "height": height}
            if not any(box["x"] < b["x"] + b["width"] + 16 and box["x"] + width + 16 > b["x"]
                       and box["y"] < b["y"] + b["height"] + 16 and box["y"] + height + 16 > b["y"] for b in occupied):
                put_position(p, asset, box["x"], box["y"])
                return
    raise ValueError("영역에 여유 공간이 없습니다. 경계를 넓힌 뒤 다시 추가해 주세요.")
