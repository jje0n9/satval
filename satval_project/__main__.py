"""Command-line entry point for the project-model milestone."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import yaml

from .model import DEFAULT_RULES, import_project, load_project


def main() -> int:
    parser = argparse.ArgumentParser(description="Import, inspect, validate and export SatVAL projects")
    commands = parser.add_subparsers(dest="command", required=True)
    incoming = commands.add_parser("import", help="Create a .satval.json project from static.P and scenario YAML")
    incoming.add_argument("--static", type=Path, required=True)
    incoming.add_argument("--scenario", type=Path, required=True)
    incoming.add_argument("--out", type=Path, required=True)
    incoming.add_argument("--name")
    incoming.add_argument("--force", action="store_true")
    for command in ("inspect", "validate", "export"):
        sub = commands.add_parser(command)
        sub.add_argument("project", type=Path)
        if command in {"validate", "export"}:
            sub.add_argument("--rules", type=Path, default=DEFAULT_RULES)
        if command == "export":
            sub.add_argument("--out-dir", type=Path, required=True)
            sub.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.command == "import":
            if args.out.exists() and not args.force:
                raise FileExistsError("Project exists; use --force to replace it")
            project = import_project(args.static, args.scenario, name=args.name)
            project.save(args.out)
            result = {"project": str(args.out), "nodes": len(project.graph()["nodes"]),
                      "flows": len(project.graph()["flows"]), "issues": [i.to_dict() for i in project.validate()]}
        else:
            project = load_project(args.project)
            if args.command == "inspect":
                result = {"name": project.name, "schema_version": project.schema_version,
                          "entries": project.entries, "targets": project.analysis.get("target_ids", []),
                          "goals": [g.render() for g in project.goals], **project.graph()}
            elif args.command == "validate":
                issues = project.validate(args.rules)
                result = {"valid": not any(i.severity == "error" for i in issues), "issues": [i.to_dict() for i in issues]}
            else:
                paths = project.export_inputs(args.out_dir, rules=args.rules, overwrite=args.force)
                result = {key: str(path) for key, path in paths.items()}
                result["warnings"] = [i.to_dict() for i in project.validate(args.rules) if i.severity == "warning"]
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.command == "validate" and not result["valid"]:
            return 2
        return 0
    except (ValueError, OSError, TypeError, KeyError, yaml.YAMLError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
