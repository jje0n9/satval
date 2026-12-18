"SPARTA updater helper"

from __future__ import annotations

import logging
from typing import Optional

from .models import AffectedTechnique, ExistingRule, ParsedRulesFile, Technique
from .predicate_dict import families_for

logger = logging.getLogger(__name__)


class AffectedDetector:
    "SPARTA updater helper"

    def __init__(
        self,
        parsed: ParsedRulesFile,
        capability_families: Optional[dict[str, set[str]]] = None,
        all_techniques: Optional[list[Technique]] = None,
    ):
        self.parsed = parsed
        self.families = families_for(parsed) if capability_families is None else capability_families
        self.all_techniques = all_techniques or []
        self._head_to_rules: dict[str, list[ExistingRule]] = {}
        self._body_to_rules: dict[str, list[ExistingRule]] = {}
        for rule in self.parsed.rules:
            self._head_to_rules.setdefault(rule.head_predicate, []).append(rule)
            for bp in rule.body_predicates:
                self._body_to_rules.setdefault(bp, []).append(rule)

    def detect(
        self,
        source_technique_id: str,
        generated_heads: set[str],
        max_affected: int = 10,
    ) -> list[AffectedTechnique]:
        "SPARTA updater instruction.\n"
        anchors = self._find_orphan_anchors(generated_heads)
        if not anchors:
            return []

        results: list[AffectedTechnique] = []
        results.extend(self._find_direct_consumers(anchors, source_technique_id))
        results.extend(self._find_slot_compatible_consumers(anchors, source_technique_id))

        merged = _merge_affected_by_technique(results)
        return merged[:max_affected]

    def _find_orphan_anchors(self, generated_heads: set[str]) -> set[str]:
        "SPARTA updater instruction.\n"
        return generated_heads & self.eligible_heads(self.parsed)

    @staticmethod
    def eligible_heads(parsed: ParsedRulesFile) -> set[str]:
        """Pass 2 considers declared predicates without an existing producer."""
        return {d.name for d in parsed.derived} - {r.head_predicate for r in parsed.rules}

    def _find_direct_consumers(
        self, anchors: set[str], source_technique_id: str,
    ) -> list[AffectedTechnique]:
        "SPARTA updater helper"
        results: list[AffectedTechnique] = []
        for anchor in anchors:
            for rule in self._body_to_rules.get(anchor, []):
                if rule.sparta_id and (
                    rule.sparta_id == source_technique_id
                    or rule.sparta_id.startswith(source_technique_id + ".")
                ):
                    continue
                results.append(AffectedTechnique(
                    technique_id=rule.sparta_id or "(unknown)",
                    technique_name=self._resolve_technique_name(rule.sparta_id),
                    affected_rules=[rule],
                    anchor_predicates={anchor},
                    matched_body_predicates={anchor},
                    detection_signal="direct",
                    family_name=None,
                    confidence=1.0,
                ))
        return results

    def _find_slot_compatible_consumers(
        self, anchors: set[str], source_technique_id: str,
    ) -> list[AffectedTechnique]:
        "SPARTA updater helper"
        family_preds: dict[str, str] = {}  # pred → family_name
        for anchor in anchors:
            for fname, members in self.families.items():
                if anchor in members:
                    for member in members:
                        if member not in anchors:
                            family_preds[member] = fname

        if not family_preds:
            return []

        results: list[AffectedTechnique] = []
        for pred, fname in family_preds.items():
            for rule in self._body_to_rules.get(pred, []):
                if rule.sparta_id and (
                    rule.sparta_id == source_technique_id
                    or rule.sparta_id.startswith(source_technique_id + ".")
                ):
                    continue
                related_anchors = {
                    a for a in anchors if a in self.families.get(fname, set())
                }
                results.append(AffectedTechnique(
                    technique_id=rule.sparta_id or "(unknown)",
                    technique_name=self._resolve_technique_name(rule.sparta_id),
                    affected_rules=[rule],
                    anchor_predicates=related_anchors,
                    matched_body_predicates={pred},
                    detection_signal="slot_compatible",
                    family_name=fname,
                    confidence=0.7,
                ))
        return results

    def _resolve_technique_name(self, sparta_id: Optional[str]) -> str:
        if not sparta_id:
            return "(unknown)"
        base_id = sparta_id.split(".")[0] if "." in sparta_id else sparta_id
        for tech in self.all_techniques:
            if tech.id == base_id:
                return tech.name
        return "(unknown)"


def _merge_affected_by_technique(
    affected_list: list[AffectedTechnique],
) -> list[AffectedTechnique]:
    "SPARTA updater instruction.\n"
    by_tid: dict[str, AffectedTechnique] = {}
    for at in affected_list:
        if at.technique_id in by_tid:
            existing = by_tid[at.technique_id]
            existing.anchor_predicates |= at.anchor_predicates
            existing.matched_body_predicates |= at.matched_body_predicates
            seen = {r.line_start for r in existing.affected_rules}
            for r in at.affected_rules:
                if r.line_start not in seen:
                    existing.affected_rules.append(r)
                    seen.add(r.line_start)
            if at.detection_signal not in existing.detection_signal:
                existing.detection_signal += f"+{at.detection_signal}"
            existing.confidence = max(existing.confidence, at.confidence)
        else:
            by_tid[at.technique_id] = AffectedTechnique(
                technique_id=at.technique_id,
                technique_name=at.technique_name,
                affected_rules=list(at.affected_rules),
                anchor_predicates=set(at.anchor_predicates),
                matched_body_predicates=set(at.matched_body_predicates),
                detection_signal=at.detection_signal,
                family_name=at.family_name,
                confidence=at.confidence,
            )
    return sorted(by_tid.values(), key=lambda x: -x.confidence)
