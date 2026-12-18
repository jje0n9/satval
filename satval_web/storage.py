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
        raise ValueError("Select a host for the stored data.")
    info = node["storage"]
    if host is None and info["fact_ids"]:
        raise ValueError("A store with data or permissions must have a host.")
    if host and any(n["id"] != node["id"] and n.get("storage", {}).get("host") == host
                    and n["storage"]["path"] == info["path"] for n in nodes.values()):
        raise ValueError("A store with this ID already exists on the host.")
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
            raise ValueError("Add local login accounts to a host.")
        value = op["account"]
        predicate, args = "hostAccount", [node["id"], value]
    else:
        if info is None:
            raise ValueError("Select a data store.")
        if action == "storage_host":
            change_host(p, node, op["host"], nodes)
            return
        host, path = info["host"], info["path"]
        if not host:
            raise ValueError("Set the storage host first.")
        if action == "storage_material":
            sat, value = op["satellite"], op["material"]
            if nodes.get(sat, {}).get("kind") != "satellite" and sat not in info["materials"]:
                raise ValueError("Select the satellite that the data concerns.")
            if value not in MATERIALS and value not in info["materials"].get(sat, []):
                raise ValueError("Select a stored-data type.")
            predicate, args = "dataArtifact", [host, path, sat, value]
        else:
            value = op["role"]
            predicate, args = "localFileProtection", [host, value, "read", path]
        remember_store(p, node)
    enabled = op["enabled"]
    if type(enabled) is not bool or not isinstance(value, str):
        raise ValueError("Check the item and its selected state.")
    matches = [s for s in p.facts if s.fact.predicate == predicate and list(map(atom, s.fact.arguments)) == args]
    if enabled and not matches:
        if not ATOM.fullmatch(value):
            raise ValueError("Enter an ID starting with a lowercase letter and containing letters, digits, or underscores.")
        p.add_fact(Fact(predicate, args).render() + ".")
    for statement in matches[1:] if enabled else matches:
        p.remove_fact(statement.id)
