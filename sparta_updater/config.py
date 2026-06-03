"""Configuration and shared helpers for the SPARTA updater."""

import os
import re
from pathlib import Path
from typing import Optional


PACKAGE_DIR = Path(__file__).resolve().parent
BASE_DIR = PACKAGE_DIR.parent

RULES_FILE = Path(os.environ.get(
    "SATVAL_RULES_FILE",
    str(BASE_DIR / "SatVAL_rules.P"),
))
RULE_INDEX_FILE = Path(os.environ.get(
    "SATVAL_RULE_INDEX_FILE",
    str(BASE_DIR / "satval_input_generator" / "rule_index_SatVAL_rules.json"),
))
CACHE_DIR = PACKAGE_DIR / "cache"
VERSION_FILE = PACKAGE_DIR / "sparta_version.json"

# ── SPARTA URL ────────────────────────────────────────────────

SPARTA_BASE = "https://sparta.aerospace.org"
SPARTA_TECHNIQUE_INDEX = f"{SPARTA_BASE}/technique/SPARTA"
SPARTA_TECHNIQUE_URL = f"{SPARTA_BASE}/technique/{{id}}"       # .format(id=...)


CACHE_TTL_DAYS = 7
REQUEST_DELAY_SEC = 1.5
USER_AGENT = "SatVAL-SPARTA-Updater/1.0"


EXCLUDED_TECHNIQUES: set[str] = {
    "REC-0005.03",   # Proximity Operations
    "IA-0005",
    "EX-0015",       # Side-Channel Attack
    "EX-0017",       # Kinetic Physical Attack
    "EX-0018",       # Non-Kinetic Physical Attack
    "LM-0004",       # Visiting Vehicle Interface
    "RD-0005",       # Non-Cyber Capabilities
}

# ── LLM ───────────────────────────────────────────────────────

OLLAMA_URL = "http://localhost:11434"
OLLAMA_DEFAULT_MODEL = "qwen2.5-coder:14b"
CLAUDE_DEFAULT_MODEL = "claude-sonnet-4-20250514"

CROSS_REF_STOPWORDS = {
    "the", "and", "can", "may", "via", "use", "for", "with", "from",
    "that", "this", "into", "been", "being", "are", "was", "will",
    "not", "its", "also", "such", "any", "all", "has", "have",
    "which", "would", "could", "should", "these", "those", "them",
    "they", "their", "there", "where", "when", "what", "than",
    "other", "more", "about", "over", "used", "using", "through",
    "adversary", "satellite", "spacecraft", "space", "system", "systems",
    "attack", "attacks", "target", "access", "information",
    "communication", "communications", "data", "network",
    "ground", "mission", "vehicle", "component", "software",
    "service", "capability", "ability", "order", "allow",
    "mode", "links", "traffic", "signal", "signals", "link",
    "frequency", "control", "provide", "provides", "based",
    "level", "specific", "type", "types", "perform", "during",
    "between", "within", "multiple", "include", "includes",
    "different", "possible", "known", "make", "well",
    "technique", "techniques", "example", "following", "various",
    "often", "however", "result", "results", "requires",
    "operations", "operation", "segment", "segments",
    "payload", "command", "commands", "transmit", "receive",
}


SPARTA_ID_IN_DESC_RE = re.compile(
    r"^(EXF|EX|PER|DE|LM|IA|RD|REC|IMP)\s+(\d{4})(?:\s+(\d{2}))?\b"
)



def is_excluded(technique_id: str) -> bool:
    """Return True when a technique is intentionally outside SatVAL scope."""
    if technique_id in EXCLUDED_TECHNIQUES:
        return True
    for excl in EXCLUDED_TECHNIQUES:
        if technique_id.startswith(excl + "."):
            return True
    return False


def normalize_sparta_id(desc_id: str) -> Optional[str]:
    """Normalize a rule_desc SPARTA id such as 'EX 0001 01'."""
    desc_id = desc_id.strip()
    if not desc_id:
        return None
    if re.match(r"^(EXF|EX|PER|DE|LM|IA|RD|REC|IMP)-\d{4}(?:\.\d{2})?$", desc_id):
        return desc_id
    m = SPARTA_ID_IN_DESC_RE.match(desc_id)
    if not m:
        return None
    tactic, num, sub = m.group(1), m.group(2), m.group(3)
    result = f"{tactic}-{num}"
    if sub:
        result += f".{sub}"
    return result


def denormalize_sparta_id(canonical: str) -> str:
    """Convert a canonical SPARTA id to the rule_desc text form."""
    canonical = canonical.strip()
    # "EX-0001.01" → "EX 0001 01"
    result = canonical.replace("-", " ").replace(".", " ")
    return result
