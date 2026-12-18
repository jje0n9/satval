"""Project host-scoped file and account facts onto editable DFD assets."""
from hashlib import sha256

from .prolog import ATOM


MATERIALS = {
    "command_details": "Command operations material",
    "status_data": "Status telemetry",
    "fsw_dev_environment": "Flight-software development material",
    "fsw_security_testing_tools": "Flight-software security-testing material",
    "mission_conops": "Mission objectives and concept of operations",
}


def atom(term):
    # Keep quoted legacy paths as valid Prolog terms. Simple quoted IDs compare
    # equal to their unquoted forms without rewriting the original statement.
    if term.startswith("'") and term.endswith("'") and ATOM.fullmatch(term[1:-1]):
        return term[1:-1]
    return term


def literal(term):
    return bool(ATOM.fullmatch(term)) or term.startswith(("'", '"'))


def store_key(fact):
    if fact.signature not in {"dataArtifact/4", "localFileProtection/4"}:
        return None
    host = atom(fact.arguments[0])
    path = atom(fact.arguments[1 if fact.predicate == "dataArtifact" else 3])
    if ATOM.fullmatch(host) and literal(path):
        return host, path
    return None


def project_inventory(nodes, metadata, facts):
    stores = {}
    accounts = {}
    for s in facts:
        f = s.fact
        key = store_key(f)
        if key:
            stores.setdefault(key, []).append(s)
        elif f.signature == "hostAccount/2":
            host, account = map(atom, f.arguments)
            if ATOM.fullmatch(host) and literal(account):
                accounts.setdefault(host, {})[s.id] = account
                nodes.setdefault(host, {"id": host, "kind": "process"})

    bindings = {}
    for nid, node in nodes.items():
        meta = metadata.get(nid, {})
        host = meta.get("storage_host") or node.get("parent_id")
        path = meta.get("storage_path", nid)
        is_store = meta.get("dfd_type", node.get("kind")) == "data_store"
        if is_store or ((host, path) in stores and node.get("kind") == "component"):
            bindings[(host, path)] = nid
            node["storage"] = {"host": host, "path": path, "materials": {}, "readers": [], "fact_ids": []}
            if not node.get("parent_id") and meta.get("storage_parent"):
                node["parent_id"] = meta["storage_parent"]

    for (host, path), statements in stores.items():
        nodes.setdefault(host, {"id": host, "kind": "process"})
        nid = bindings.get((host, path))
        if nid is None:
            # File names are local to a host and can also contain slashes. The
            # drawing ID must be globally unique, stable and a valid Prolog atom.
            digest = sha256((host + "\0" + path).encode()).hexdigest()[:20]
            nid = "store_" + digest
            while nid in nodes:
                nid += "_"
            nodes[nid] = {"id": nid, "kind": "data_store", "parent_id": host}
        info = nodes[nid]["storage"] = {"host": host, "path": path, "materials": {}, "readers": [], "fact_ids": []}
        for s in statements:
            info["fact_ids"].append(s.id)
            f = s.fact
            if f.predicate == "dataArtifact":
                sat, material = map(atom, f.arguments[2:])
                if not ATOM.fullmatch(sat) or not literal(material):
                    continue
                items = info["materials"].setdefault(sat, [])
                if material not in items:
                    items.append(material)
            elif atom(f.arguments[2]) == "read" and literal(atom(f.arguments[1])):
                role = atom(f.arguments[1])
                if role not in info["readers"]:
                    info["readers"].append(role)
        nodes[nid].setdefault("fact_ids", []).extend(info["fact_ids"])

    for nid, node in nodes.items():
        kind = node.get("kind", "process")
        shape = metadata.get(nid, {}).get("dfd_type", "process" if kind in {"component", "process"} else kind)
        if nid in accounts or ("storage" not in node and (shape == "process" or kind in {"ground_station", "satellite", "attacker"})):
            node["host_accounts"] = accounts.get(nid, {})
