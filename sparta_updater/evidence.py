"""Review existing rule occurrences and documentary claims against versioned text."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path

from .chain_map_builder import atom_signature, rule_inner, source_rule_id, split_top_level_commas
from .predicate_dict import get_all_descriptions


def rule_inventory(parsed) -> dict:
    inventory = defaultdict(dict)
    lines = parsed.raw_text.splitlines()
    meanings = get_all_descriptions(parsed)
    for index, rule in enumerate(parsed.rules, 1):
        if not rule.sparta_id:
            continue
        rid = source_rule_id(lines, rule.line_start) or f"R{index:04}"
        head, body = rule_inner(rule.raw_text)
        atoms = [("H", "conclusion", head)]
        atoms.extend((f"P{i}", "premise", term) for i, term in enumerate(split_top_level_commas(body), 1))
        inventory[rule.sparta_id][rid] = {
            f"{rid}.{key}": {"role": role, "term": term, "meaning": meanings.get(atom_signature(term), "")}
            for key, role, term in atoms
        }
    return dict(inventory)


def system_prompt():
    prompts = Path(__file__).with_name("prompts")
    return (prompts / "predicate_evidence_review.txt").read_text(encoding="utf-8") + "\n" + (
        prompts / "source_evidence_ko.txt").read_text(encoding="utf-8")


def request_data(item, inventory, assumptions):
    slots = {key: slot for rule in inventory.values() for key, slot in rule.items()}
    return {"technique": item["current"]["technique"], "current": item["current"],
            "previous": item["previous"], "changed_sentences": item["changes"],
            "slots": slots, "assumptions": assumptions}


def unresolved(slot, role, reason):
    return {"slot": slot, "role": role, "basis": "unresolved", "grade": None,
            "modality": "unknown", "claim": "", "scope": "", "reason": reason,
            "case": None, "evidence": [], "status": "unresolved"}


def _validate_card(card, data):
    role = card.get("role")
    slot = card.get("slot")
    if role not in ("premise", "conclusion") or not isinstance(slot, str):
        raise ValueError("Invalid role or slot")
    slots = data["slots"]
    if slot not in slots and not (slot.startswith("source.") and slot[7:].isdigit()):
        raise ValueError(f"Unknown slot {slot}")
    if slot in slots and role != slots[slot]["role"]:
        raise ValueError(f"Role does not match {slot}")
    basis = card.get("basis")
    if basis not in ("source", "interpretation", "representation", "assumption", "unresolved"):
        raise ValueError("Unknown basis")
    if not isinstance(card.get("reason"), str) or not card["reason"].strip():
        raise ValueError("Review reasoning is missing")
    if basis == "unresolved":
        if card.get("grade") is not None or card.get("evidence"):
            raise ValueError("An unresolved slot must be ungraded without attributed evidence")
        result = unresolved(slot, role, card["reason"])
        for field in ("claim", "scope"):
            if isinstance(card.get(field), str):
                result[field] = card[field]
        return result
    for field in ("claim", "scope", "case"):
        if not isinstance(card.get(field), str) or not card[field].strip():
            raise ValueError(f"Missing {field}")
    if card.get("modality") not in ("required", "conditional", "example", "possible", "stated"):
        raise ValueError("Missing or invalid modality")
    grade = card.get("grade")
    if grade not in ("H", "M", "L") or (grade == "H" and basis in ("interpretation", "representation")):
        raise ValueError("Invalid evidence grade")
    references = card.get("evidence")
    if not isinstance(references, list) or not references:
        raise ValueError("A claim needs a citation")
    locations = set()
    verified = []
    for ref in references:
        where, key, quote = ref["from"], ref["id"], ref["quote"]
        if where in ("current", "previous"):
            document = data.get(where) or {}
            text = document.get("sentences", {}).get(key, "")
        elif where == "assumptions":
            text = data["assumptions"].get(key, "")
        elif where == "rule" and key == slot and key in slots:
            text = slots[key]["term"]
        else:
            raise ValueError(f"Invalid evidence reference {where}/{key}")
        if not isinstance(quote, str) or not quote.strip() or quote not in text:
            raise ValueError(f"Quotation is absent at {where}/{key}")
        locations.add(where)
        citation = {"from": where, "id": key, "quote": quote}
        if where in ("current", "previous"):
            citation.update(snapshot=document["snapshot"], release=document["release"], url=document["url"])
        verified.append(citation)
    primary = {"source": "current", "interpretation": "current", "representation": "rule",
               "assumption": "assumptions"}[basis]
    if primary not in locations:
        raise ValueError(f"{basis} requires evidence from {primary}")
    return {key: card[key] for key in ("slot", "role", "basis", "grade", "modality",
                                       "claim", "scope", "case", "reason")} | {
        "evidence": verified, "status": "draft"}


def review_cards(data, proposal):
    """Keep every occurrence. A mistaken or missing citation cannot silently pass."""
    cards = {}
    errors = []
    if not isinstance(proposal, dict) or not isinstance(proposal.get("cards"), list):
        proposal = {"cards": []}
        errors.append("Expected a JSON object containing a cards array")
    seen = set()
    for index, card in enumerate(proposal["cards"], 1):
        try:
            if not isinstance(card, dict):
                raise ValueError("Expected an object")
            slot = card["slot"]
            if slot in seen:
                cards.pop(slot, None)
                raise ValueError(f"Duplicate slot {slot}")
            seen.add(slot)
            cards[slot] = _validate_card(card, data)
        except (ValueError, TypeError, KeyError) as exc:
            errors.append(f"card {index}: {exc}")
            if isinstance(card, dict):
                key, role = card.get("slot"), card.get("role")
                if isinstance(key, str) and key.startswith("source.") and key[7:].isdigit() and role in ("premise", "conclusion"):
                    cards[key] = unresolved(key, role, str(exc))
    for key, slot in data["slots"].items():
        if key not in cards:
            errors.append(f"Missing valid card for {key}")
            cards[key] = unresolved(key, slot["role"], "유효한 검토 카드가 제출되지 않았습니다.")
        cards[key]["term"] = slot["term"]
    if not data["slots"]:
        for role in ("premise", "conclusion"):
            if not any(card["role"] == role for card in cards.values()):
                errors.append(f"Missing source assessment for {role}")
                key = f"missing.{role}"
                cards[key] = unresolved(key, role, "이 역할에 해당하는 원문 판단이 제출되지 않았습니다.")
    groups = []
    proposed = proposal.get("groups", [])
    if not isinstance(proposed, list):
        errors.append("Expected a groups array")
        proposed = []
    for group in proposed:
        try:
            members, operator = group["members"], group["operator"]
            if operator not in ("AND", "OR") or not isinstance(members, list) or len(set(members)) < 2:
                raise ValueError("A logical group requires distinct members and an AND/OR operator")
            if any(m not in cards or cards[m]["status"] != "draft" or cards[m]["role"] != "premise" for m in members):
                raise ValueError("Group refers to an unresolved, missing or non-premise card")
            sid, quote, reason = group["sentence"], group["quote"], group["reason"]
            if not (isinstance(quote, str) and quote.strip() and quote in data["current"]["sentences"].get(sid, "")
                    and isinstance(reason, str) and reason.strip()):
                raise ValueError("Group needs its own exact source citation and reason")
            groups.append({"members": members, "operator": operator, "sentence": sid, "quote": quote,
                           "reason": reason, "snapshot": data["current"]["snapshot"], "status": "draft"})
        except (ValueError, KeyError, TypeError) as exc:
            errors.append(f"group: {exc}")
    return {"status": "incomplete" if errors else "draft", "errors": errors,
            "cards": list(cards.values()), "groups": groups}
