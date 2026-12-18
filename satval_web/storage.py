"""Transactional edits to storage contents, file permissions, and local accounts."""
from satval_project.inventory import MATERIALS, atom
from satval_project.prolog import ATOM, Fact


def remember_store(p, node):
    info = node["storage"]
    meta = p.diagram["nodes"].setdefault(node["id"], {})
    meta.update(model_node=True, kind="data_store", dfd_type="data_store",
                storage_path=info["path"], storage_host=info["host"])
    if node.get("parent_id") and not any(
        s.fact.signature == "componentOf/2" and s.fact.arguments[0] == node["id"] for s in p.facts
    ):
        meta["storage_parent"] = node["parent_id"]
    return meta


def change_host(p, node, host, nodes):
    if host is not None and (host not in nodes or "host_accounts" not in nodes[host] or host == node["id"]):
        raise ValueError("자료를 보관할 호스트를 선택하세요.")
    info = node["storage"]
    if host is None and info["fact_ids"]:
        raise ValueError("보관 자료나 권한이 있는 저장소에는 호스트가 필요합니다.")
    if host and any(n["id"] != node["id"] and n.get("storage", {}).get("host") == host
                    and n["storage"]["path"] == info["path"] for n in nodes.values()):
        raise ValueError("이 호스트에 같은 ID의 저장소가 이미 있습니다.")
    meta = remember_store(p, node)
    if host != info["host"]:
        for s in p.facts:
            if s.id in info["fact_ids"]:
                p.replace_fact(s.id, Fact(s.fact.predicate, [host, *s.fact.arguments[1:]]).render() + ".")
    meta["storage_host"] = host


def move_store(p, node, parent, nodes):
    # On the open canvas keep the existing file owner. Entering another host
    # changes the host on its inventory and ACL facts in the same transaction.
    if "storage" in node:
        change_host(p, node, parent or node["storage"]["host"], nodes)
        p.diagram["nodes"][node["id"]].pop("storage_parent", None)


def edit_inventory(p, node, nodes, op):
    action = op["type"]
    info = node.get("storage")
    if action == "host_account":
        if "host_accounts" not in node:
            raise ValueError("로컬 로그인 계정은 호스트에 추가하세요.")
        value = op["account"]
        predicate, args = "hostAccount", [node["id"], value]
    else:
        if info is None:
            raise ValueError("데이터 저장소를 선택하세요.")
        if action == "storage_host":
            change_host(p, node, op["host"], nodes)
            return
        host, path = info["host"], info["path"]
        if not host:
            raise ValueError("자료를 보관할 호스트를 먼저 지정하세요.")
        if action == "storage_material":
            sat, value = op["satellite"], op["material"]
            if nodes.get(sat, {}).get("kind") != "satellite" and sat not in info["materials"]:
                raise ValueError("자료의 대상 위성을 선택하세요.")
            if value not in MATERIALS and value not in info["materials"].get(sat, []):
                raise ValueError("보관할 자료 종류를 선택하세요.")
            predicate, args = "dataArtifact", [host, path, sat, value]
        else:
            value = op["role"]
            predicate, args = "localFileProtection", [host, value, "read", path]
        remember_store(p, node)
    enabled = op["enabled"]
    if type(enabled) is not bool or not isinstance(value, str):
        raise ValueError("항목과 선택 여부를 확인하세요.")
    matches = [s for s in p.facts if s.fact.predicate == predicate and list(map(atom, s.fact.arguments)) == args]
    if enabled and not matches:
        if not ATOM.fullmatch(value):
            raise ValueError("ID는 소문자로 시작하는 영문·숫자·밑줄로 입력하세요.")
        p.add_fact(Fact(predicate, args).render() + ".")
    for statement in matches[1:] if enabled else matches:
        p.remove_fact(statement.id)
