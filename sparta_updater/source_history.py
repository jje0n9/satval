"""Versioned Description observations. Observing a page never acknowledges a rule change."""
from __future__ import annotations

from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from .config import SPARTA_TECHNIQUE_URL


def technique_url(tech_id: str) -> str:
    return SPARTA_TECHNIQUE_URL.format(id=tech_id.replace(".", "/")) + "/"


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sentences(description: str) -> dict[str, str]:
    """Return verbatim spans; do not cut numbered identifiers or common abbreviations."""
    spans = []
    start = 0
    for boundary in re.finditer(r"""[.!?]+["'”’)]*(?=\s|$)""", description):
        prefix = description[start:boundary.end()].strip()
        if re.search(r"\b(?:e\.g|i\.e|vs|[A-Z](?:\.[A-Z])+)\.$", prefix, re.I):
            continue
        if prefix:
            spans.append(prefix)
        start = boundary.end()
    if description[start:].strip():
        spans.append(description[start:].strip())
    return {f"S{i}": span for i, span in enumerate(spans, 1)}


@dataclass(frozen=True)
class Source:
    technique: str
    title: str
    description: str
    release: str
    url: str
    origin: str
    modified: str | None = None
    retired: bool = False

    def snapshot(self) -> dict:
        record = asdict(self)
        return {**record, "snapshot": digest(json.dumps(record, sort_keys=True)),
                "sentences": sentences(self.description)}


def from_bundle(path: Path) -> tuple[str, dict[str, Source]]:
    bundle = json.loads(path.read_text(encoding="utf-8-sig"))
    objects = bundle["objects"]
    release = next((obj["x_sparta_version"] for obj in objects
                    if obj.get("type") == "x-sparta-collection" and obj.get("x_sparta_version")), None)
    if not release:
        raise ValueError("SPARTA collection version is missing from the STIX bundle")
    pages = {}
    for obj in objects:
        if obj.get("type") != "attack-pattern":
            continue
        ref = next((ref for ref in obj.get("external_references", [])
                    if ref.get("source_name", "").lower() == "sparta" and ref.get("external_id")), None)
        if not ref:
            continue
        tid = ref["external_id"]
        page = Source(tid, obj["name"], obj.get("description", ""), release,
                      ref.get("url") or technique_url(tid), "stix", obj.get("modified"),
                      bool(obj.get("revoked") or obj.get("x_mitre_deprecated") or
                           obj.get("x_sparta_deprecated") or "deprecated" in obj["name"].lower()))
        if tid in pages:
            raise ValueError(f"Ambiguous source: multiple objects for {tid} in release {release}")
        pages[tid] = page
    if not pages:
        raise ValueError("Bundle has no SPARTA attack-pattern descriptions")
    return release, pages


def sentence_diff(previous: dict | None, current: dict) -> list[dict]:
    old = previous["sentences"] if previous else {}
    new = current["sentences"]
    normalize = lambda lines: [" ".join(value.split()) for value in lines.values()]
    matcher = SequenceMatcher(None, normalize(old), normalize(new), autojunk=False)
    return [{"operation": tag, "before": list(old)[a:b], "after": list(new)[c:d]}
            for tag, a, b, c, d in matcher.get_opcodes() if tag != "equal"]


class History:
    def __init__(self, directory: Path, rules: Path):
        self.directory = directory
        self.directory.mkdir(parents=True, exist_ok=True)
        self.database = directory / "source-history.sqlite3"
        self.corpus = str(rules.resolve())
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS observations (
                    seq INTEGER PRIMARY KEY, corpus TEXT NOT NULL, tech TEXT NOT NULL,
                    run TEXT NOT NULL, snapshot TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS history_lookup ON observations(corpus, tech, seq);
                CREATE TABLE IF NOT EXISTS citations (
                    corpus TEXT NOT NULL, tech TEXT NOT NULL, rules_sha256 TEXT NOT NULL,
                    snapshot_id TEXT NOT NULL, sentence TEXT NOT NULL, slot TEXT NOT NULL, run TEXT NOT NULL,
                    PRIMARY KEY(corpus,tech,rules_sha256,snapshot_id,sentence,slot,run));
                CREATE TABLE IF NOT EXISTS applications (
                    corpus TEXT NOT NULL, tech TEXT NOT NULL, run TEXT NOT NULL,
                    snapshot_id TEXT NOT NULL, rules_sha256 TEXT NOT NULL, rule_ids TEXT NOT NULL,
                    PRIMARY KEY(corpus, tech, run));
            """)

    def connect(self):
        return sqlite3.connect(self.database, timeout=30)

    def observe(self, targets, pages, release, announcements, rule_ids, rules_digest, comparison=None) -> dict:
        run = uuid4().hex
        report = {"schema_version": 1, "run": run, "observed_at": datetime.now(timezone.utc).isoformat(),
                  "release": release, "rules": self.corpus, "rules_sha256": rules_digest, "techniques": {}}
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for tid in dict.fromkeys(targets):
                row = db.execute("SELECT run,snapshot FROM observations WHERE corpus=? AND tech=? "
                                 "ORDER BY seq DESC LIMIT 1", (self.corpus, tid)).fetchone()
                previous = json.loads(row[1]) if row else None
                if comparison is not None:
                    old = comparison[1].get(tid)
                    previous = old.snapshot() if old and old.description.strip() else None
                page = pages.get(tid)
                item = {"previous": previous, "previous_run": row[0] if row and comparison is None else None,
                        "compared_with": "specified_bundle" if comparison else "last_successful_observation",
                        "current": None, "announcement": announcements.get(tid),
                        "associated_rule_ids": rule_ids.get(tid, []), "changes": [], "affected_draft_cards": []}
                applied = db.execute("SELECT run,snapshot_id,rules_sha256,rule_ids FROM applications "
                                     "WHERE corpus=? AND tech=? ORDER BY rowid DESC LIMIT 1",
                                     (self.corpus, tid)).fetchone()
                item["last_rule_application"] = ({"run": applied[0], "snapshot": applied[1],
                        "rules_sha256": applied[2], "rule_ids": json.loads(applied[3])} if applied else None)
                report["techniques"][tid] = item
                if not page or not page.description.strip():
                    item["status"] = "unavailable"
                    item["disposition"] = "review_retirement" if announcements.get(tid) == "retired" else "defer"
                    continue
                current = page.snapshot()
                changes = sentence_diff(previous, current)
                if current["retired"] or announcements.get(tid) == "retired":
                    status = "retired"
                elif previous is None:
                    new_id = announcements.get(tid) == "new" or (comparison is not None and tid not in comparison[1])
                    status = "new" if new_id else "first_observation"
                elif changes:
                    status = "modified"
                elif any(previous[k] != current[k] for k in ("title", "retired", "url")):
                    status = "metadata_changed"
                else:
                    status = "unchanged"
                disposition = {"retired": "review_retirement", "modified": "review_replacement",
                               "unchanged": "retain", "metadata_changed": "review_metadata"}.get(status, "review")
                if not item["associated_rule_ids"] and status != "retired":
                    disposition = "review_addition"
                item.update(current=current, changes=changes, status=status, disposition=disposition)
                changed = {s for change in changes for s in change["before"]}
                if previous and changed:
                    citations = db.execute("SELECT sentence,slot,run FROM citations WHERE corpus=? AND tech=? "
                                           "AND rules_sha256=? AND snapshot_id=? ORDER BY sentence,slot,run",
                                           (self.corpus, tid, rules_digest, previous["snapshot"]))
                    item["affected_draft_cards"] = [{"sentence": s, "slot": slot, "review_run": r}
                                                     for s, slot, r in citations if s in changed]
                db.execute("INSERT INTO observations(corpus,tech,run,snapshot) VALUES (?,?,?,?)",
                           (self.corpus, tid, run, json.dumps(current, ensure_ascii=False)))
        return report

    def record_citations(self, report: dict):
        with closing(self.connect()) as db, db:
            for tid, item in report["techniques"].items():
                review = item.get("evidence_review", {})
                for card in review.get("cards", []):
                    for ref in card["evidence"]:
                        if ref["from"] == "current":
                            db.execute("INSERT OR IGNORE INTO citations VALUES (?,?,?,?,?,?,?)",
                                       (self.corpus, tid, report["rules_sha256"], ref["snapshot"],
                                        ref["id"], card["slot"], report["run"]))

    def record_applications(self, report: dict, added: dict, rules_digest: str):
        with closing(self.connect()) as db, db:
            for tid, rule_ids in added.items():
                current = report["techniques"].get(tid, {}).get("current")
                if current and rule_ids:
                    db.execute("INSERT OR IGNORE INTO applications VALUES (?,?,?,?,?,?)",
                               (self.corpus, tid, report["run"], current["snapshot"],
                                rules_digest, json.dumps(rule_ids)))

    def write_report(self, report: dict) -> Path:
        path = self.directory / (report["run"] + ".json")
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
        return path
