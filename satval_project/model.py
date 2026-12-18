"""Canonical project data, graph projection and checked legacy-file export.

Static facts are structured statements, not a second copy of a mutable graph.
The future editor uses graph() for display and the editing methods below to
change those facts. Physical settings live only in the inline scenario mapping.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import hashlib
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import re
from uuid import uuid4

import yaml

from .prolog import ATOM, Fact, Statement, parse_document, parse_fact, parse_term, strip_comments, valid_term
from .scenario import entity_configs, import_scenario, satellite_list
from . import inventory


SCHEMA_VERSION = 1
DEFAULT_RULES = Path(__file__).resolve().parents[1] / "SatVAL_rules.P"
DECLARATIONS = {"attacker": "attacker", "satellite": "satellite", "groundStation": "ground_station"}
FLOW_TYPES = {"internalBusConnection": "internal_bus", "hacl": "network_access"}
from .goals import GOAL_TEMPLATES
# Explicit target positions; unknown advanced goals remain unchanged.
GOAL_TARGETS = {t['id']: (t['arguments'].index('target'),) for t in GOAL_TEMPLATES}
GOAL_TARGETS['lateralMovementComp'] = (3,)
GOAL_TARGETS['impact'] = (0,)
GOAL_TARGETS['nativeFunctionImpact'] = (1,)


@dataclass(frozen=True)
class Issue:
    severity: str
    code: str
    message: str
    location: str = ""

    def to_dict(self) -> dict:
        return self.__dict__.copy()


class ProjectValidationError(ValueError):
    def __init__(self, issues: list[Issue]):
        self.issues = issues
        super().__init__("; ".join(f"{i.location}: {i.message}" for i in issues if i.severity == "error"))


def _write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _catalog(path: Path) -> dict[str, list[str]]:
    text = path.read_text(encoding="utf-8-sig")
    result = {}
    for match in re.finditer(r"^\s*(?:primitive|derived)\((\w+)\(([^)]*)\)\)", strip_comments(text), re.M):
        args = [arg.strip() for arg in match.group(2).split(",") if arg.strip()]
        result[f"{match.group(1)}/{len(args)}"] = args
    return result


@lru_cache(maxsize=4)
def _graph_catalog(path, modified, size):
    return _catalog(path)


@dataclass
class Project:
    name: str
    statements: list[Statement] = field(default_factory=list)
    scenario: dict = field(default_factory=dict)
    diagram: dict = field(default_factory=lambda: {"nodes": {}, "boundaries": [], "viewport": {"x": 0, "y": 0, "zoom": 1}})
    analysis: dict = field(default_factory=lambda: {"target_ids": []})
    provenance: dict = field(default_factory=dict)
    extensions: dict = field(default_factory=dict)
    schema_version: int = SCHEMA_VERSION

    @property
    def facts(self) -> list[Statement]:
        return [s for s in self.statements if s.fact and s.fact.predicate != "attackGoal"]

    @property
    def goals(self) -> list[Fact]:
        return [s.fact for s in self.statements if s.fact and s.fact.predicate == "attackGoal"]

    @property
    def entries(self) -> list[str]:
        return [s.fact.arguments[0] for s in self.facts
                if s.fact.signature == "attackerLocated/1"]

    def static_text(self) -> str:
        return "".join(statement.render() for statement in self.statements)

    def add_fact(self, text: str) -> str:
        fact = parse_fact(text)
        if fact is None:
            raise ValueError("Expected one supported Prolog fact ending in a full stop")
        sid = "s_" + uuid4().hex
        self.statements.append(Statement(sid, "\n" + text.strip(), fact))
        return sid

    def replace_fact(self, statement_id: str, text: str) -> None:
        fact = parse_fact(text)
        if fact is None:
            raise ValueError("Expected one supported Prolog fact")
        statement = next((s for s in self.statements if s.id == statement_id), None)
        if statement is None or statement.fact is None:
            raise ValueError(f"Editable fact not found: {statement_id}")
        statement.fact = fact

    def remove_fact(self, statement_id: str) -> None:
        for index, statement in enumerate(self.statements):
            if statement.id == statement_id:
                if statement.fact is None:
                    raise ValueError("Opaque statements must be edited explicitly as legacy source")
                # Retain leading comments when removing a managed statement.
                rendered = statement.render()
                clean = strip_comments(rendered)
                first = next((i for i, char in enumerate(clean) if not char.isspace()), len(clean))
                self.statements[index] = Statement(statement.id, rendered[:first])
                return
        raise ValueError(f"Fact not found: {statement_id}")

    def set_entry(self, location_id: str) -> None:
        if location_id not in {node["id"] for node in self.graph()["nodes"]}:
            raise ValueError(f"Unknown entry asset: {location_id}")
        for statement in list(self.facts):
            if statement.fact.predicate == "attackerLocated":
                self.remove_fact(statement.id)
        self.add_fact(f"attackerLocated({location_id}).")

    def set_target(self, asset_id: str, *, goals: list[str]) -> None:
        """Set an explicit target and goals; automatic goal selection is phase 3."""
        if asset_id not in {node["id"] for node in self.graph()["nodes"]}:
            raise ValueError(f"Unknown target asset: {asset_id}")
        if not goals:
            raise ValueError("At least one explicit goal is required in the model-only phase")
        parsed = [parse_term(goal.rstrip().removesuffix(".")) for goal in goals]
        if any(goal is None or goal.predicate == "attackGoal" for goal in parsed):
            raise ValueError("Pass goal terms, for example modifyOnBoardValues(att, comp)")
        for statement in list(self.statements):
            if statement.fact and statement.fact.predicate == "attackGoal":
                self.remove_fact(statement.id)
        for goal in parsed:
            self.add_fact(f"attackGoal({goal.render()}).")
        self.analysis["target_ids"] = [asset_id]

    def add_node(self, asset_id: str, kind: str, *, parent_id: str | None = None,
                 physical: dict | None = None, label: str | None = None,
                 dfd_type: str | None = None) -> None:
        if not isinstance(asset_id, str) or not ATOM.fullmatch(asset_id):
            raise ValueError("Asset IDs must start with a lowercase letter and use letters, digits or underscores")
        known = {node["id"] for node in self.graph()["nodes"]}
        if asset_id in known:
            raise ValueError(f"Duplicate asset: {asset_id}")
        predicates = {value: key for key, value in DECLARATIONS.items()}
        if kind not in {*predicates, "component"}:
            raise ValueError(f"Unsupported asset kind: {kind}")
        if kind == "component" and parent_id not in known:
            raise ValueError("A component requires an existing parent asset")
        entities = self.scenario.setdefault("entities", {})
        if physical is not None:
            if kind == "component":
                raise ValueError("Physical host configuration belongs to its parent, not a component")
            if "id" in physical and physical["id"] != asset_id:
                raise ValueError("Physical configuration ID does not match asset ID")
            if kind in {"attacker", "ground_station"} and kind in entities:
                raise ValueError(f"Only one physical {kind} is supported")
            config = deepcopy(physical)
            config["id"] = asset_id
            if kind == "satellite":
                entities["satellite"] = satellite_list(entities["satellite"]) if "satellite" in entities else []
                entities["satellite"].append(config)
            else:
                entities[kind] = config
        if kind == "component":
            self.add_fact(f"componentOf({asset_id}, {parent_id}).")
        else:
            self.add_fact(f"{predicates[kind]}({asset_id}).")
        self.diagram["nodes"][asset_id] = {
            "label": label or asset_id, "x": 0, "y": 0,
            "dfd_type": dfd_type or ("process" if kind == "component" else "external_entity"),
        }

    def add_flow(self, source: str, target: str, kind: str, *, protocol: str = "", port: int = 0) -> str:
        known = {node["id"] for node in self.graph()["nodes"]}
        if source not in known or target not in known:
            raise ValueError("Both flow endpoints must exist")
        if kind in {"rf", "isl"}:
            raise ValueError("RF/ISL availability is computed by SatVAL; do not assert it as a drawing edge")
        if kind in {"internal_bus", "network_access"} and not ATOM.fullmatch(protocol):
            raise ValueError("Flow protocol must be a lowercase Prolog atom")
        if kind == "internal_bus":
            fact = Fact("internalBusConnection", [source, target, protocol])
        elif kind == "network_access":
            if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
                raise ValueError("Port must be an integer from 0 to 65535")
            fact = Fact("hacl", [source, target, protocol, str(port)])
        elif kind == "ground_link":
            raise ValueError("Set ground-station to satellite operational relationships in the asset-area properties.")
        else:
            raise ValueError(f"Unsupported flow kind: {kind}")
        return self.add_fact(fact.render() + ".")

    def graph(self) -> dict:
        """Return a derived editor view; physical radio edges are not invented."""
        nodes: dict[str, dict] = {}
        operating_modes = {}
        for asset, meta in self.diagram.get("nodes", {}).items():
            if meta.get("model_node"):
                nodes[asset] = {"id": asset, "kind": meta.get("kind", "process")}
        for kind, config in entity_configs(self.scenario):
            if isinstance(config.get("id"), str):
                nodes[config["id"]] = {"id": config["id"], "kind": kind, "physical": deepcopy(config)}
        for statement in self.facts:
            fact = statement.fact
            if fact.predicate in DECLARATIONS and len(fact.arguments) == 1:
                asset = fact.arguments[0]
                if ATOM.fullmatch(asset):
                    nodes.setdefault(asset, {"id": asset})["kind"] = DECLARATIONS[fact.predicate]
            elif fact.signature == "componentOf/2" and all(ATOM.fullmatch(a) for a in fact.arguments):
                child, parent = fact.arguments
                nodes.setdefault(child, {"id": child}).update(kind="component", parent_id=parent)
            elif fact.signature == "operatingMode/2":
                entity, mode = map(inventory.atom, fact.arguments)
                if ATOM.fullmatch(entity):
                    nodes.setdefault(entity, {"id": entity})
                    operating_modes[entity] = mode
            elif fact.signature == "attackerLocated/1" and ATOM.fullmatch(fact.arguments[0]):
                asset = fact.arguments[0]
                nodes.setdefault(asset, {"id": asset, "kind": "external_entity"})
            elif fact.predicate in {"networkServiceInfo", "localFileProtection"} and fact.arguments:
                asset = fact.arguments[0]
                if ATOM.fullmatch(asset):
                    nodes.setdefault(asset, {"id": asset})
            elif fact.signature in {"reconSourceAvailable/3", "dataArtifact/4"}:
                # Restore the satellite even if its physical declaration was only in scenario.yaml.
                satellite = fact.arguments[2 if fact.predicate == "dataArtifact" else 0]
                if satellite.startswith("'") and satellite.endswith("'"):
                    satellite = satellite[1:-1]
                if ATOM.fullmatch(satellite):
                    nodes.setdefault(satellite, {"id": satellite}).setdefault("kind", "satellite")
        # Standalone endpoints and assets referenced only by capabilities must also
        # survive P -> DFD -> P, without requiring a made-up componentOf fact.
        rule_stat = DEFAULT_RULES.stat()
        roles = _graph_catalog(DEFAULT_RULES, rule_stat.st_mtime_ns, rule_stat.st_size)
        asset_roles = {"_att", "_comp", "_comp1", "_comp2", "_host", "_sat", "_gs", "_node", "_target", "_payload", "_src", "_dst", "_loc"}
        for statement in self.facts:
            fact = statement.fact
            for role, asset in zip(roles.get(fact.signature, []), fact.arguments):
                if role in asset_roles and ATOM.fullmatch(asset):
                    nodes.setdefault(asset, {"id": asset, "kind": "process"})
        inventory.project_inventory(nodes, self.diagram.get("nodes", {}), self.facts)
        flows = []
        relationships = []
        for statement in self.facts:
            fact = statement.fact
            for asset in set(fact.arguments) & nodes.keys():
                ids = nodes[asset].setdefault("fact_ids", [])
                if statement.id not in ids:
                    ids.append(statement.id)
            if fact.predicate in FLOW_TYPES and len(fact.arguments) >= 2:
                flows.append({"id": statement.id, "source": fact.arguments[0], "target": fact.arguments[1],
                              "kind": FLOW_TYPES[fact.predicate], "arguments": fact.arguments[2:], "origin": "declared"})
            elif fact.signature == "compLink/2":
                relationships.append({"id": statement.id, "source": fact.arguments[0], "target": fact.arguments[1],
                                      "kind": "ground_link"})
        flows.extend(deepcopy(self.diagram.get("flows", [])))
        for index, node in enumerate(nodes.values()):
            node.setdefault("kind", "process")
            meta = self.diagram.get("nodes", {}).get(node["id"], {})
            if node["kind"] in {"satellite", "component", "process", "data_store"} or meta.get("template"):
                node["operating_mode"] = operating_modes.get(node["id"], "")
            node["label"] = meta.get("label", node.get("storage", {}).get("path", node["id"]))
            node["dfd_type"] = "data_store" if "storage" in node else meta.get("dfd_type", "process" if node["kind"] in {"component", "process"} else "external_entity")
            node["position"] = {"x": meta.get("x", (index % 4) * 260), "y": meta.get("y", (index // 4) * 180)}
            node["entry"] = node["id"] in self.entries
            node["target"] = node["id"] in self.analysis.get("target_ids", [])
        for flow in flows:
            flow.setdefault("arguments", [])
        boundaries = [{"x": 40, "y": 40, "width": 600, "height": 360, "label": "Trust boundary", "members": [], **deepcopy(b)}
                      for b in self.diagram.get("boundaries", [])]
        return {"nodes": list(nodes.values()), "flows": flows, "relationships": relationships,
                "boundaries": boundaries,
                "viewport": deepcopy(self.diagram.get("viewport", {}))}

    def validate(self, rules: Path = DEFAULT_RULES) -> list[Issue]:
        from .validation import validate_project
        return validate_project(self, Path(rules), _catalog)

    def to_dict(self) -> dict:
        return {"schema_version": self.schema_version, "name": self.name,
                "statements": [s.to_dict() for s in self.statements],
                "scenario": deepcopy(self.scenario), "diagram": deepcopy(self.diagram),
                "analysis": deepcopy(self.analysis), "provenance": deepcopy(self.provenance),
                "extensions": deepcopy(self.extensions)}

    @classmethod
    def from_dict(cls, data: dict) -> Project:
        if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != SCHEMA_VERSION:
            raise ValueError(f"Unsupported project schema_version; expected {SCHEMA_VERSION}")
        fields = {"schema_version", "name", "statements", "scenario", "diagram", "analysis", "provenance", "extensions"}
        if set(data) - fields:
            raise ValueError("Unknown project fields; store custom data in extensions")
        if not isinstance(data.get("name"), str) or not isinstance(data.get("statements"), list):
            raise ValueError("Project needs a name and statements list")
        for key in fields - {"schema_version", "name", "statements"}:
            if not isinstance(data.get(key, {}), dict):
                raise ValueError(f"{key} must be a mapping")
        diagram = data.get("diagram", {})
        if not isinstance(diagram.get("nodes", {}), dict) or any(not isinstance(meta, dict) for meta in diagram.get("nodes", {}).values()):
            raise ValueError("diagram.nodes must map asset IDs to layout objects")
        if not isinstance(diagram.get("boundaries", []), list) or not isinstance(diagram.get("viewport", {}), dict):
            raise ValueError("diagram needs a boundaries list and viewport object")
        def coordinates(item, fields):
            for key in fields:
                if key in item and (isinstance(item[key], bool) or not isinstance(item[key], (int, float)) or not math.isfinite(item[key])):
                    raise ValueError(f"Diagram {key} must be a finite number")
        for asset, meta in diagram.get("nodes", {}).items():
            if not isinstance(asset, str) or not ATOM.fullmatch(asset):
                raise ValueError("Diagram node IDs must be Prolog atoms")
            coordinates(meta, ("x", "y", "width", "height"))
            for flag in ("container", "trust_boundary"):
                if flag in meta and type(meta[flag]) is not bool:
                    raise ValueError(f"Diagram {flag} must be boolean")
            if meta.get("width", 1) <= 0 or meta.get("height", 1) <= 0:
                raise ValueError("Container dimensions must be positive")
            if "label" in meta and not isinstance(meta["label"], str):
                raise ValueError("Diagram labels must be strings")
            if "dfd_type" in meta and meta["dfd_type"] not in {"process", "data_store", "external_entity"}:
                raise ValueError("Unknown DFD type")
            for key in ("storage_host", "storage_parent"):
                if meta.get(key) is not None and (not isinstance(meta[key], str) or not ATOM.fullmatch(meta[key])):
                    raise ValueError("Invalid storage host ID")
            if "storage_path" in meta and (not isinstance(meta["storage_path"], str)
                                          or not inventory.literal(meta["storage_path"]) or not valid_term(meta["storage_path"])):
                raise ValueError("Invalid storage ID")
            if meta.get("model_node") and meta.get("kind", "process") not in {"process", "data_store", "external_entity"}:
                raise ValueError("Unknown diagram-only node kind")
        boundary_ids = set()
        for boundary in diagram.get("boundaries", []):
            if not isinstance(boundary, dict) or not isinstance(boundary.get("id"), str):
                raise ValueError("Each boundary needs a string ID")
            if boundary["id"] in boundary_ids or boundary["id"] in diagram.get("nodes", {}):
                raise ValueError("Boundary IDs must be unique")
            if not isinstance(boundary.get("members", []), list) or any(not isinstance(m, str) for m in boundary.get("members", [])):
                raise ValueError("Boundary members must be asset IDs")
            boundary_ids.add(boundary["id"])
            coordinates(boundary, ("x", "y", "width", "height"))
            if not isinstance(boundary.get("label", ""), str) or boundary.get("width", 600) < 100 or boundary.get("height", 360) < 80:
                raise ValueError("Invalid boundary label or dimensions")
        coordinates(diagram.get("viewport", {}), ("x", "y", "zoom"))
        if not 0.05 <= diagram.get("viewport", {}).get("zoom", 1) <= 4:
            raise ValueError("Viewport zoom must be between 0.05 and 4")
        if not isinstance(diagram.get("flows", []), list) or any(
            not isinstance(flow, dict) or not all(isinstance(flow.get(key), str) for key in ("id", "source", "target", "kind"))
            for flow in diagram.get("flows", [])
        ):
            raise ValueError("diagram.flows must contain named connections with source and target IDs")
        flow_ids = set()
        if not isinstance(diagram.get("flow_metadata", {}), dict) or any(not isinstance(value, dict) for value in diagram.get("flow_metadata", {}).values()):
            raise ValueError("Flow metadata must map IDs to property objects")
        for meta in diagram.get("flow_metadata", {}).values():
            if "route_offset" in meta:
                offset = meta["route_offset"]
                if not isinstance(offset, dict) or not {"x", "y"} <= offset.keys():
                    raise ValueError("Flow route offset needs x and y coordinates")
                coordinates(offset, ("x", "y"))
        for flow in diagram.get("flows", []):
            if flow["id"] in flow_ids or flow["kind"] not in {"data_flow", "rf", "isl"} or flow.get("origin") != "design":
                raise ValueError("Diagram flows must have unique IDs and describe design intent")
            if not isinstance(flow.get("label", ""), str):
                raise ValueError("Flow labels must be strings")
            if "analysis_excluded" in flow and type(flow["analysis_excluded"]) is not bool:
                raise ValueError("Flow analysis_excluded must be boolean")
            if not isinstance(flow.get("arguments", []), list):
                raise ValueError("Flow arguments must be a list")
            flow_ids.add(flow["id"])
        targets = data.get("analysis", {}).get("target_ids", [])
        if not isinstance(targets, list) or any(not isinstance(target, str) for target in targets):
            raise ValueError("analysis.target_ids must be a list of asset IDs")
        statements = []
        for item in data["statements"]:
            if not isinstance(item, dict) or set(item) != {"id", "source", "fact"}:
                raise ValueError("Each statement must contain id, source and fact")
            if not isinstance(item["id"], str) or not isinstance(item["source"], str):
                raise ValueError("Statement id and source must be strings")
            fact_data = item["fact"]
            if fact_data is not None and (not isinstance(fact_data, dict) or set(fact_data) != {"predicate", "arguments"}):
                raise ValueError("Invalid structured fact")
            statements.append(Statement(item["id"], item["source"], Fact(**fact_data) if fact_data is not None else None))
        if len({s.id for s in statements}) != len(statements):
            raise ValueError("Duplicate statement IDs")
        values = {key: deepcopy(value) for key, value in data.items() if key != "statements"}
        values["diagram"] = {"nodes": {}, "boundaries": [], "viewport": {"x": 0, "y": 0, "zoom": 1}, **values.get("diagram", {})}
        values["analysis"] = {"target_ids": [], **values.get("analysis", {})}
        return cls(statements=statements, **values)

    def save(self, path: Path) -> None:
        """Draft projects may be saved before they pass execution validation."""
        data = self.to_dict()
        self.from_dict(data)
        _write_atomic(Path(path), json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n")

    def export_inputs(self, directory: Path, *, rules: Path = DEFAULT_RULES, overwrite: bool = False) -> dict[str, Path]:
        from .exchange import export_static
        issues = self.validate(rules)
        if any(issue.severity == "error" for issue in issues):
            raise ProjectValidationError(issues)
        directory = Path(directory)
        paths = {"static": directory / "static.P", "scenario": directory / "scenario.yaml"}
        if not overwrite and any(path.exists() for path in paths.values()):
            raise FileExistsError("Export files already exist; choose a new directory or pass overwrite=True")
        texts = {"static": export_static(self), "scenario": yaml.safe_dump(self.scenario, allow_unicode=True, sort_keys=False)}
        for key, path in paths.items():
            _write_atomic(path, texts[key])
        return paths


def import_project(static_path: Path, scenario_path: Path | None = None, *, name: str | None = None) -> Project:
    static_path = Path(static_path)
    source = static_path.read_text(encoding="utf-8-sig")
    from .exchange import extract_metadata, restore_metadata
    source, metadata = extract_metadata(source)
    scenario, sources = import_scenario(scenario_path) if scenario_path is not None else ({}, {})
    project = Project(name or static_path.parent.name, parse_document(source), scenario)
    project.provenance = {
        "static_name": static_path.name, "static_sha256": hashlib.sha256(static_path.read_bytes()).hexdigest(),
        "scenario_sources": sources,
    }
    for goal in project.goals:
        if len(goal.arguments) != 1:
            continue
        inner = parse_term(goal.arguments[0])
        if inner:
            for index in GOAL_TARGETS.get(inner.predicate, ()):
                if index < len(inner.arguments):
                    project.analysis["target_ids"].append(inner.arguments[index])
    if metadata is not None:
        restore_metadata(project, metadata)
        if name:
            project.name = name
    else:
        for node in project.graph()["nodes"]:
            project.diagram["nodes"][node["id"]] = {"label": node["label"], "dfd_type": node["dfd_type"], **node["position"]}
    return project


def load_project(path: Path) -> Project:
    def unique_pairs(items: list[tuple[str, object]]) -> dict:
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    def bad_constant(value: str) -> None:
        raise ValueError(f"Non-finite JSON value: {value}")

    return Project.from_dict(json.loads(Path(path).read_text(encoding="utf-8-sig"),
                                        object_pairs_hook=unique_pairs, parse_constant=bad_constant))
