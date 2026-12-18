"""DFD presentation carried in Prolog comments; executable facts stay authoritative."""
from __future__ import annotations

import base64
from collections import defaultdict, deque
from copy import deepcopy
import json
import re

MARKER = re.compile(r"\n% @satval-dfd-v1 ([A-Za-z0-9_-]+)\n?\Z")


def export_static(project) -> str:
    metadata = {
        "version": 1, "name": project.name, "diagram": deepcopy(project.diagram),
        "analysis": deepcopy(project.analysis),
        "extensions": deepcopy(project.extensions),
        "facts": [{"id": s.id, "text": s.fact.render()} for s in project.statements if s.fact],
    }
    encoded = base64.urlsafe_b64encode(json.dumps(metadata, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()).decode().rstrip("=")
    return project.static_text() + "\n% @satval-dfd-v1 " + encoded + "\n"


def extract_metadata(source: str) -> tuple[str, dict | None]:
    match = MARKER.search(source)
    if not match:
        return source, None
    try:
        value = json.loads(base64.urlsafe_b64decode(match[1] + "=" * (-len(match[1]) % 4)))
    except (ValueError, UnicodeError) as exc:
        raise ValueError("Could not read DFD annotation metadata.") from exc
    if not isinstance(value, dict) or value.get("version") != 1 or not isinstance(value.get("facts"), list):
        raise ValueError("Unsupported DFD annotation metadata.")
    return source[:match.start()], value


def restore_metadata(project, metadata: dict) -> None:
    """Bind metadata to matching facts only; never replace edited Prolog with metadata."""
    from .model import Project, FLOW_TYPES
    from .prolog import parse_term
    bindings = defaultdict(deque)
    seen = set()
    flow_bindings = defaultdict(list)
    for item in metadata["facts"]:
        if not isinstance(item, dict) or not isinstance(item.get("text"), str) or not isinstance(item.get("id"), str) or item["id"] in seen:
            raise ValueError("Invalid fact ID in DFD annotation.")
        bindings[item["text"]].append(item["id"])
        term = parse_term(item["text"])
        if term and term.predicate in FLOW_TYPES:
            flow_bindings[(term.predicate, *term.arguments[:2])].append(item["id"])
        seen.add(item["id"])
    assigned = set()
    for index, statement in enumerate(project.statements):
        candidates = bindings[statement.fact.render()] if statement.fact else []
        while candidates and candidates[0] in assigned:
            candidates.popleft()
        fallback = flow_bindings[(statement.fact.predicate, *statement.fact.arguments[:2])] if statement.fact and statement.fact.predicate in FLOW_TYPES else []
        if candidates:
            statement.id = candidates.popleft()
        elif len(fallback) == 1 and fallback[0] not in assigned:
            statement.id = fallback[0]
        else:
            identifier = f"import_{index}"
            while identifier in seen:
                identifier += "_"
            statement.id = identifier
            seen.add(identifier)
        assigned.add(statement.id)
    project.diagram = deepcopy(metadata.get("diagram", {}))
    old_parents = {term.arguments[0]: term.arguments[1] for item in metadata["facts"]
                   if (term := parse_term(item["text"])) and term.signature == "componentOf/2"}
    new_parents = {s.fact.arguments[0]: s.fact.arguments[1] for s in project.facts if s.fact.signature == "componentOf/2"}
    if old_parents != new_parents:
        project.diagram.pop("layout_version", None)
    project.name = str(metadata.get("name") or project.name)
    project.extensions = deepcopy(metadata.get("extensions", {}))
    # Goals in actual source take priority over old selection metadata.
    had_goals = any((term := parse_term(item["text"])) and term.predicate == "attackGoal" for item in metadata["facts"])
    if not project.goals and not had_goals:
        project.analysis = deepcopy(metadata.get("analysis", {"target_ids": []}))
    Project.from_dict(project.to_dict())


def conversion_report(project) -> dict:
    """Every drawing edge has an explicit export disposition, including omissions."""
    graph = project.graph()
    statements = {s.id: s for s in project.statements}
    flows = []
    for flow in graph["flows"]:
        statement = statements.get(flow["id"])
        declared = bool(statement and statement.fact)
        status = ("static" if declared else "annotation" if flow.get("analysis_excluded")
                  else "scenario" if flow["kind"] in {"rf", "isl"} else "logical")
        flows.append({"id": flow["id"], "source": flow["source"], "target": flow["target"],
                      "label": project.diagram.get("flow_metadata", {}).get(flow["id"], {}).get("label") or flow.get("label") or flow["kind"], "status": status,
                      "fact": statement.fact.render() + "." if declared else None})
    relationships = [{**relation, "fact": statements[relation["id"]].fact.render() + "."}
                     for relation in graph["relationships"]]
    return {"flows": flows, "relationships": relationships, "unmapped_count": 0,
            "logical_count": sum(f["status"] == "logical" for f in flows),
            "scenario_count": sum(f["status"] == "scenario" for f in flows),
            "annotation_count": sum(f["status"] == "annotation" for f in flows),
            "static_count": sum(f["status"] == "static" for f in flows),
            "diagram_only_nodes": [n["id"] for n in graph["nodes"] if not n.get("fact_ids") and not n.get("physical")],
            "opaque_statements": [s.id for s in project.statements if s.opaque]}


def replace_static(project, text):
    from .model import Project, GOAL_TARGETS
    from .prolog import parse_document, parse_term
    source, metadata = extract_metadata(text)
    if metadata is None:
        _, metadata = extract_metadata(export_static(project))
    updated = Project(project.name, parse_document(source), deepcopy(project.scenario))
    for goal in updated.goals:
        term = parse_term(goal.arguments[0]) if len(goal.arguments) == 1 else None
        if term:
            updated.analysis["target_ids"].extend(term.arguments[i] for i in GOAL_TARGETS.get(term.predicate, ()) if i < len(term.arguments))
    restore_metadata(updated, metadata)
    # Removed executable assets should not remain as phantom imported elements;
    # explicitly diagram-only elements still survive in the comment metadata.
    before = {n["id"] for n in project.graph()["nodes"] if n.get("fact_ids")}
    referenced = {a for s in updated.facts for a in s.fact.arguments}
    # Legacy path strings and per-host store IDs may have a distinct drawing ID.
    referenced.update(n["id"] for n in updated.graph()["nodes"] if n.get("storage", {}).get("fact_ids"))
    for asset in before - referenced:
        updated.diagram.get("nodes", {}).pop(asset, None)
    live = {n["id"] for n in updated.graph()["nodes"]}
    for boundary in updated.diagram.get("boundaries", []):
        boundary["members"] = [m for m in boundary.get("members", []) if m in live]
    updated.diagram["flows"] = [f for f in updated.diagram.get("flows", []) if f["source"] in live and f["target"] in live]
    updated.provenance = deepcopy(project.provenance)
    updated.extensions = deepcopy(project.extensions)
    return updated
