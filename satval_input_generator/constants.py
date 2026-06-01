# SatVAL input generator constants.
from __future__ import annotations

import re
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent

ATOM_RE = re.compile(r"^[A-Za-z0-9_]+$")
REQUIRED_MARGIN_DB = 3.0
DEFAULT_RULE_INDEX_PATH = PACKAGE_DIR / "rule_index_SatVAL_rules.json"

QUAL_PHYS = "phys"
QUAL_FRAME = "frame"

ROLE_NORMAL = "normal"
ROLE_ATTACKER = "attacker"

ASSET_SCOPE_DETAILED = "detailed"
ASSET_SCOPE_BOUNDARY_ONLY = "boundary_only"

ATTACK_GOAL_RE = re.compile(r"\battackGoal\s*\((.*?)\)\s*\.", re.DOTALL)
PRIMITIVE_DECL_RE = re.compile(r"^\s*primitive\s*\((.*?)\)\s*\.\s*$")

BUILTIN_LEAF_PREDICATES = {
    "fail/0",
    "true/0",
}


__all__ = [name for name in globals() if not name.startswith("__")]
