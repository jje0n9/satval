"""Resolve scenario includes while retaining source documents for inspection."""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml


class UniqueKeyLoader(yaml.SafeLoader):
    pass


def _mapping(loader: UniqueKeyLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise ValueError("Scenario YAML mapping keys must be strings")
        if key in result:
            raise ValueError(f"Duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def json_values(value: Any, ancestors: frozenset[int] = frozenset()) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        if id(value) in ancestors:
            raise ValueError("Recursive YAML aliases are not supported")
        ancestors = ancestors | {id(value)}
        if isinstance(value, list):
            return [json_values(v, ancestors) for v in value]
        return {k: json_values(v, ancestors) for k, v in value.items()}
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    raise ValueError(f"Unsupported YAML value: {type(value).__name__}")


def satellite_list(value: Any) -> list[dict]:
    if isinstance(value, dict) and "satellites" in value:
        return satellite_list(value["satellites"])
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list) and all(isinstance(item, dict) for item in value):
        return value
    raise ValueError("Satellite input must be a mapping or list of mappings")


def import_scenario(path: Path) -> tuple[dict, dict]:
    path = Path(path).resolve()
    sources: dict[str, str] = {}

    def read(file: Path, label: str) -> list:
        text = file.read_text(encoding="utf-8-sig")
        sources[label] = text
        return [json_values(doc) for doc in yaml.load_all(text, Loader=UniqueKeyLoader)
                if doc is not None]

    def one(file: Path, label: str) -> dict:
        docs = read(file, label)
        if len(docs) != 1 or not isinstance(docs[0], dict):
            raise ValueError(f"{label} must contain one YAML mapping")
        return docs[0]

    result = deepcopy(one(path, "scenario.yaml"))
    includes = result.get("include")
    if includes:
        if not isinstance(includes, dict):
            raise ValueError("include must be a mapping")
        if result.get("entities"):
            raise ValueError("Use include or entities, not both; resolve this ambiguity before import")
        if not isinstance(includes.get("attacker"), str):
            raise ValueError("include.attacker must name a YAML file")
        entities = {"attacker": one(path.parent / includes["attacker"], includes["attacker"])}
        if includes.get("ground_station"):
            name = includes["ground_station"]
            entities["ground_station"] = one(path.parent / name, name)
        names = includes.get("satellites", [])
        if isinstance(names, str):
            names = [names]
        if not isinstance(names, list) or any(not isinstance(name, str) for name in names):
            raise ValueError("include.satellites must be a file name or list of file names")
        sats = []
        for name in names:
            for doc in read(path.parent / name, name):
                sats.extend(satellite_list(doc))
        entities["satellite"] = sats
        result.pop("include")
        result["entities"] = entities
    else:
        result.pop("include", None)
        entities = result.get("entities", {})
        if not isinstance(entities, dict):
            raise ValueError("entities must be a mapping")
        if "satellite" in entities:
            entities["satellite"] = satellite_list(entities["satellite"])
    return result, sources


def entity_configs(scenario: dict) -> list[tuple[str, dict]]:
    entities = scenario.get("entities", {})
    if not isinstance(entities, dict):
        raise ValueError("scenario.entities must be a mapping")
    result = []
    for key, kind in (("attacker", "attacker"), ("ground_station", "ground_station")):
        value = entities.get(key)
        if value is not None:
            if not isinstance(value, dict):
                raise ValueError(f"scenario.entities.{key} must be a mapping")
            result.append((kind, value))
    if "satellite" in entities:
        result.extend(("satellite", sat) for sat in satellite_list(entities["satellite"]))
    return result
