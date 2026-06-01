"""LLM backends and prompt builders for SatVAL rule generation."""

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Optional

import requests

from .config import (
    CLAUDE_DEFAULT_MODEL,
    CROSS_REF_STOPWORDS,
    OLLAMA_DEFAULT_MODEL,
    OLLAMA_URL,
)
from .models import (
    AffectedTechnique,
    AssessmentResult,
    CandidateBodySlot,
    ExistingRule,
    GeneratedRule,
    ParsedRulesFile,
    SubTechDecision,
    Tactic,
    Technique,
)
from .chain_map import ChainMapLoader
from .parser import RulesParser
from .predicate_dict import format_for_prompt as predicate_dict_prompt
from .predicate_dict import get_all_descriptions as get_predicate_descriptions
from .predicate_dict import get_predicate_keywords
from .rule_summary import RuleSummaryBuilder
from .sparta_cross_ref import SpartaCrossRef

logger = logging.getLogger(__name__)



class LLMBackend(ABC):
    """Abstract LLM backend interface."""

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Return generated text for a system/user prompt pair."""

    @abstractmethod
    def name(self) -> str:
        """Return a human-readable backend name."""


class OllamaBackend(LLMBackend):
    """Local Ollama API backend."""

    def __init__(self, model: str = OLLAMA_DEFAULT_MODEL,
                 base_url: str = OLLAMA_URL):
        self.model = model
        self.base_url = base_url.rstrip("/")

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Call Ollama /api/generate."""
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "system": system_prompt,
            "prompt": user_prompt,
            "stream": False,
            "options": {
                "temperature": 0.3,
                "num_predict": 4096,
            },
        }
        resp = requests.post(url, json=payload, timeout=900)
        resp.raise_for_status()
        return resp.json()["response"]

    def name(self) -> str:
        return f"ollama/{self.model}"


class ClaudeBackend(LLMBackend):
    """Anthropic Claude API backend."""

    def __init__(self, model: str = CLAUDE_DEFAULT_MODEL,
                 api_key: Optional[str] = None):
        try:
            import anthropic
        except ImportError:
            raise ImportError(
                "anthropic package is required for the Claude backend: pip install anthropic"
            )
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model = model

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Call the Anthropic Messages API."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            temperature=0.3,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return response.content[0].text

    def name(self) -> str:
        return f"claude/{self.model}"



_PAREN_PAIRS = {"(": ")", "[": "]", "{": "}"}

_CODE_BLOCK_RE = re.compile(
    r"```(?:prolog|Prolog)?\s*\n(.*?)```",
    re.DOTALL,
)

_NEW_PRIMITIVE_RE = re.compile(r"%\s*NEW_PRIMITIVE:\s*(\w+)/(\d+)")
_NEW_DERIVED_RE = re.compile(r"%\s*NEW_DERIVED:\s*(\w+)/(\d+)")
_NEW_TABLED_RE = re.compile(r"%\s*NEW_TABLED:\s*(\w+)/(\d+)")

_RULE_DESC_INVALID_RE = re.compile(r"[^A-Za-z0-9 _]")


class RuleGenerator:
    """Generate and validate Prolog interaction rules for SPARTA techniques."""

    def __init__(self, backend: LLMBackend,
                 parsed_rules: ParsedRulesFile,
                 parser: RulesParser,
                 original_parsed: Optional[ParsedRulesFile] = None,
                 all_techniques: Optional[list] = None):
        self.backend = backend
        self.parsed = parsed_rules
        self.parser = parser
        self.original_parsed = original_parsed or parsed_rules
        self.all_techniques: list[Technique] = all_techniques or []
        self.cross_ref = SpartaCrossRef(self.all_techniques) if self.all_techniques else None
        self.summary_builder = RuleSummaryBuilder(self.original_parsed)
        self.chain_map_loader = ChainMapLoader()


    def assess_modification_needed(
        self,
        technique: Technique,
        existing_rules: list[ExistingRule],
    ) -> AssessmentResult:
        """Ask the LLM whether a modified SPARTA technique needs rule changes."""
        system_prompt = self._build_assessment_system_prompt()
        user_prompt = self._build_assessment_prompt(technique, existing_rules)

        logger.info("Assessing whether %s needs a rule update", technique.id)

        raw = self.backend.generate(system_prompt, user_prompt)
        return self._parse_assessment_response(raw, technique)

    def _build_assessment_system_prompt(self) -> str:
        """Build the system prompt for update-need assessment."""
        return (
            "You are a Prolog rule maintainer for the SatVAL satellite attack-graph framework.\n"
            "Decide whether an updated SPARTA technique requires changes to existing SatVAL rules.\n\n"
            "Return needs_update=true when a new sub-technique, changed precondition, changed "
            "postcondition, or changed attack mechanism creates an uncovered attack path.\n"
            "Return needs_update=false when the update only edits prose, countermeasures, or risk "
            "scores, or when the existing rules already cover the changed content.\n\n"
            "Output JSON only, with no explanatory text:\n"
            "```json\n"
            '{"needs_update": true, "reason": "new sub-technique adds an uncovered ISL path"}\n'
            "```"
        )

    def _build_assessment_prompt(
        self,
        technique: Technique,
        existing_rules: list[ExistingRule],
    ) -> str:
        """Build the user prompt for update-need assessment."""
        parts = []

        parts.append(f"## MODIFIED Technique: {technique.id} - {technique.name}")
        parts.append(f"Tactic: {technique.tactic.value}")

        if technique.description:
            parts.append(f"\n## SPARTA Description:\n{technique.description[:1200]}")

        if technique.sub_techniques:
            parts.append("\n## Sub-techniques:")
            for sub in technique.sub_techniques:
                desc = sub.description[:300] if sub.description else "(no description)"
                parts.append(f"- {sub.id} {sub.name}: {desc}")

        parts.append("\n## Existing SatVAL Prolog Rules:")
        if existing_rules:
            for rule in existing_rules:
                parts.append(f"```prolog\n{rule.raw_text}\n```")
        else:
            parts.append("(no existing rules)")

        parts.append(
            "\nCompare the SPARTA information with the existing rules and decide whether "
            "the rules should be revised or regenerated. Output JSON only."
        )
        return "\n".join(parts)

    @staticmethod
    def _normalize_bool(value, default: bool = True) -> bool:
        """Normalize common JSON boolean spellings."""
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value != 0
        if isinstance(value, str):
            lower = value.strip().lower()
            if lower in ("true", "yes", "1"):
                return True
            if lower in ("false", "no", "0"):
                return False
        return default

    def _parse_assessment_response(
        self,
        raw: str,
        technique: Technique,
    ) -> AssessmentResult:
        """Extract AssessmentResult from an LLM JSON response."""
        json_str = raw
        code_match = re.search(r"```(?:json)?\s*\n(.*?)```", raw, re.DOTALL)
        if code_match:
            json_str = code_match.group(1).strip()
        else:
            brace_match = re.search(r"\{.*\}", raw, re.DOTALL)
            if brace_match:
                json_str = brace_match.group(0)

        try:
            data = json.loads(json_str)
            raw_value = data.get("needs_update", True)
            return AssessmentResult(
                technique_id=technique.id,
                needs_update=self._normalize_bool(raw_value, default=True),
                reason=data.get("reason", ""),
            )
        except json.JSONDecodeError:
            logger.warning("Failed to parse Step 0 JSON for %s; assuming update is needed", technique.id)
            return AssessmentResult(
                technique_id=technique.id,
                needs_update=True,
                reason="JSON parsing failed; defaulting to needs_update=true",
            )


    def generate_for_technique(self, technique: Technique) -> GeneratedRule:
        """Run sub-technique analysis and rule generation for one technique."""
        decisions = self.analyze_sub_techniques(technique)

        result = self.generate_rules(technique, decisions)
        return result


    def analyze_sub_techniques(self, technique: Technique) -> list[SubTechDecision]:
        """Decide whether sub-techniques should be handled separately."""
        if not technique.sub_techniques:
            return [SubTechDecision(
                technique_id=technique.id,
                sub_id=technique.id,
                handle_individually=False,
                reason="no sub-techniques; handle at parent technique level",
                distinct_primitives=[],
            )]

        system_prompt = self._build_analysis_system_prompt()
        user_prompt = self._build_analysis_prompt(technique)

        logger.info('Analyzing sub-technique handling for %s (%d sub-techniques)',
                     technique.id, len(technique.sub_techniques))

        raw = self.backend.generate(system_prompt, user_prompt)
        decisions = self._parse_analysis_response(raw, technique)
        return decisions

    def _build_analysis_system_prompt(self) -> str:
        """Build the system prompt for sub-technique handling analysis."""
        return (
            "You help design SatVAL Prolog rules for satellite attack graphs.\n"
            "For each SPARTA sub-technique, decide whether it should receive its own "
            "interaction_rule or be combined under the parent technique.\n\n"
            "Default to combined parent-level handling. Use individual=true only when "
            "the sub-technique requires materially different body predicates, link "
            "directions, assets, or attack mechanisms.\n\n"
            "Output a JSON array only, with no explanatory text:\n"
            "```json\n"
            '[\n'
            '  {"sub_id": "EX-0020.01", "individual": true,\n'
            '   "reason": "uplink and downlink paths require different linkCapable directions",\n'
            '   "distinct_primitives": ["linkCapable(..., uplink, ...)"]},\n'
            '  {"sub_id": "EX-0020.02", "individual": false,\n'
            '   "reason": "covered by the parent technique body pattern",\n'
            '   "distinct_primitives": []}\n'
            "]\n"
            "```"
        )

    def _build_analysis_prompt(self, technique: Technique) -> str:
        """Build the user prompt for sub-technique handling analysis."""
        parts = []

        parts.append(f"## Technique: {technique.id} - {technique.name}")
        parts.append(f"Tactic: {technique.tactic.value}")
        if technique.description:
            parts.append(f"\n## Description:\n{technique.description[:500]}")

        # sub-techniques
        parts.append("\n## Sub-techniques:")
        for sub in technique.sub_techniques:
            desc = sub.description[:300] if sub.description else "(no description)"
            parts.append(f"- {sub.id} {sub.name}: {desc}")

        parts.append("\n## Existing rules in the same tactic:")
        tactic_rules = self._get_tactic_examples(technique.tactic)
        if tactic_rules:
            parts.append(tactic_rules)
        else:
            parts.append("(no same-tactic examples)")

        parts.append("\n## Available primitive predicates:")
        for p in self.parsed.primitives:
            parts.append(f"  {p.name}/{p.arity}")

        parts.append(
            "\nReturn one JSON array entry per sub-technique. Use individual=false unless "
            "a separate rule is needed for rule semantics."
        )
        return "\n".join(parts)

    def _get_tactic_examples(self, tactic: Tactic, max_rules: int = 6) -> str:
        """Return compact existing-rule examples from the same tactic."""
        lines = []
        count = 0
        for rule in self.parsed.rules:
            if rule.sparta_id and count < max_rules:
                rule_tactic = rule.sparta_id.split("-")[0] if "-" in rule.sparta_id else ""
                if rule_tactic == tactic.value:
                    lines.append(
                        f"  {rule.sparta_id}: head={rule.head_predicate}, "
                        f"body=[{', '.join(rule.body_predicates[:4])}], "
                        f"conf={rule.confidence}"
                    )
                    count += 1
        return "\n".join(lines) if lines else ""

    def _parse_analysis_response(self, raw: str,
                                  technique: Technique) -> list[SubTechDecision]:
        """Parse the Step 1 sub-technique analysis response."""
        json_str = raw
        code_match = re.search(r"```(?:json)?\s*\n(.*?)```", raw, re.DOTALL)
        if code_match:
            json_str = code_match.group(1).strip()
        else:
            bracket_match = re.search(r"\[.*\]", raw, re.DOTALL)
            if bracket_match:
                json_str = bracket_match.group(0)

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError:
            logger.warning("Failed to parse Step 1 JSON; defaulting to individual handling")
            return [
                SubTechDecision(
                    technique_id=technique.id,
                    sub_id=sub.id,
                    handle_individually=True,
                    reason="JSON parsing failed; defaulting to individual handling",
                    distinct_primitives=[],
                )
                for sub in technique.sub_techniques
            ]

        decisions = []
        for item in data:
            decisions.append(SubTechDecision(
                technique_id=technique.id,
                sub_id=item.get("sub_id", technique.id),
                handle_individually=item.get("individual", True),
                reason=item.get("reason", ""),
                distinct_primitives=item.get("distinct_primitives", []),
            ))

        covered_ids = {d.sub_id for d in decisions}
        for sub in technique.sub_techniques:
            if sub.id not in covered_ids:
                decisions.append(SubTechDecision(
                    technique_id=technique.id,
                    sub_id=sub.id,
                    handle_individually=True,
                    reason="LLM response omitted this sub-technique; defaulting to individual handling",
                    distinct_primitives=[],
                ))

        return decisions


    def generate_rules(self, technique: Technique,
                       decisions: list[SubTechDecision]) -> GeneratedRule:
        """Generate Prolog rules for a technique."""
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_generation_prompt(technique, decisions)

        logger.info("Generating rules for %s", technique.id)

        raw = self.backend.generate(system_prompt, user_prompt)
        result = self._postprocess(raw, technique, decisions)

        if result.validation_errors:
            logger.warning(
                "Validation produced %d warning(s): %s",
                len(result.validation_errors), result.validation_errors
            )
            result = self._retry_on_failure(technique, decisions,
                                             result.validation_errors)

        return result

    def _build_system_prompt(self) -> str:
        """Build the core rule-generation system prompt."""
        prim_list = "\n".join(
            f"  {p.name}/{p.arity}" for p in self.parsed.primitives
        )
        deriv_list = "\n".join(
            f"  {p.name}/{p.arity}" for p in self.parsed.derived
        )
        pred_desc = predicate_dict_prompt()

        return (
            "You are a Prolog rule generator for the SatVAL satellite attack-graph framework.\n"
            "Generate MulVAL-style interaction_rule/2 clauses that extend SatVAL with "
            "SPARTA-informed attack semantics.\n\n"
            "Use this exact rule shape:\n"
            "interaction_rule(\n"
            "  (Head :-\n"
            "      Body1,\n"
            "      Body2,\n"
            "      Body3),\n"
            "  rule_desc('EX 0001 01 Description text', Confidence)\n"
            ").\n\n"
            "Constraints:\n"
            "1. Use only predicates listed below unless a genuinely new concept is needed.\n"
            "2. Reuse existing derived predicates when they already capture a body condition.\n"
            "3. Start every rule_desc with the SPARTA id in space-separated form, such as "
            "'EX 0001 01', 'IA 0007', or 'EXF 0003 02'.\n"
            "4. Confidence must be 0.1 through 1.0. Use 1.0 for direct causal rules and "
            "0.5 or lower for speculative links.\n"
            "5. Prolog variables must start with uppercase letters.\n"
            "6. Do not model out-of-scope physical or non-cyber techniques such as side-channel, "
            "kinetic physical attack, non-kinetic physical attack, rendezvous and proximity "
            "operations, visiting vehicle interfaces, or non-cyber capabilities. Excluded ids "
            "include EX-0015, EX-0017, EX-0018, IA-0005, LM-0004, RD-0005, and REC-0005.03.\n"
            "7. If you introduce a new predicate, list it before the rules using comments:\n"
            "   % NEW_PRIMITIVE: name/arity\n"
            "   % NEW_DERIVED: name/arity\n"
            "   % NEW_TABLED: name/arity\n"
            "8. rule_desc text may contain only letters, numbers, spaces, and underscores.\n"
            "9. Output only Prolog inside a ```prolog code block.\n"
            "10. Generate rules for the target technique only. Producing a predicate needed by "
            "another technique is allowed; generating that other technique's full attack behavior is not.\n\n"
            f"[Predicate descriptions]\n{pred_desc}\n\n"
            f"[Available primitive predicates]\n{prim_list}\n\n"
            f"[Available derived predicates]\n{deriv_list}"
        )

    def _build_generation_prompt(self, technique: Technique,
                                  decisions: list[SubTechDecision]) -> str:
        """Build the user prompt for rule generation."""
        parts = []

        parts.append(f"## Technique: {technique.id} - {technique.name}")
        parts.append(f"Tactic: {technique.tactic.value}")
        if technique.description:
            parts.append(f"\n## Description:\n{technique.description[:800]}")

        if technique.sub_techniques:
            parts.append("\n## Sub-techniques and handling decisions:")
            for sub in technique.sub_techniques:
                decision = next(
                    (d for d in decisions if d.sub_id == sub.id), None
                )
                mode = "individual" if (decision and decision.handle_individually) else "combined"
                reason = decision.reason if decision else ""
                desc = sub.description[:200] if sub.description else ""
                parts.append(
                    f"- {sub.id} {sub.name} -> [{mode}] {reason}\n"
                    f"  Description: {desc}"
                )
        else:
            parts.append("\n(no sub-techniques; generate rules for the parent technique)")

        cross_ref_ids: list[str] = []
        cross_refs: list = []
        if self.cross_ref:
            cross_refs = self.cross_ref.find_related(technique)
            cross_ref_ids = list({r.source_technique_id for r in cross_refs})

        context = self._build_context_twotrack(
            technique, cross_refs=cross_refs, cross_ref_ids=cross_ref_ids,
        )
        parts.append(context)

        candidates = self._collect_candidate_body_slots(
            technique, cross_ref_ids=cross_ref_ids,
        )
        consumer_mode = self._infer_consumer_mode(candidates)
        shortlist_text = self._format_candidate_shortlist(candidates, consumer_mode)

        if shortlist_text:
            parts.append(shortlist_text)

        if len(candidates) < 3:
            all_heads = {r.head_predicate for r in self.parsed.rules}
            shortlist_names = {c.name for c in candidates}
            remaining = sorted(all_heads - shortlist_names)[:8]
            if remaining:
                all_desc = get_predicate_descriptions()
                hint_lines = []
                for h in remaining:
                    arity = next((p.arity for p in self.parsed.derived if p.name == h), None)
                    if arity is not None:
                        key = f"{h}/{arity}"
                        desc = all_desc.get(key, f"{h}/{arity}")
                        hint_lines.append(f"  {desc}")
                if hint_lines:
                    parts.append(
                        "\n## Other available derived predicates (fallback)\n"
                        + "\n".join(hint_lines)
                    )

        parts.append(
            "\n## Rule generation procedure\n"
            "Follow these steps before writing Prolog:\n\n"
            "### Step 0: Extract attack clauses\n"
            "Read the parent and sub-technique descriptions. Identify phrases for "
            "preconditions, attacker action, and postconditions.\n\n"
            "### Step A: Map preconditions to existing body predicates\n"
            "Prefer existing derived predicates over low-level primitive expansion "
            "when a derived predicate already captures the needed meaning. If a body-slot "
            "shortlist is provided, examine it first.\n\n"
            "### Step A-0: Existing derived reuse priority\n\n"
            "Before expanding a precondition into low-level primitives, check whether\n"
            "an existing derived predicate already captures that meaning.\n\n"
            "Rules:\n"
            "1. If an existing derived predicate matches the meaning of a needed body\n"
            "   condition, prefer that derived predicate over primitive expansion.\n"
            "2. If a shortlist of candidate body-slot predicates is provided below,\n"
            "   examine that shortlist first.\n"
            "3. Do not include both a derived predicate and the primitives that derive\n"
            "   it in the same rule body.\n"
            "4. If related or sibling rules show the same head with different body slots,\n"
            "   preserve the head and vary only the core body slot.\n"
            "5. Use primitive-level body conditions only when no suitable existing\n"
            "   derived predicate exists.\n\n"
            "### Step B: Map postconditions to heads\n"
            "Choose an existing derived head when appropriate. Introduce a new derived "
            "predicate only when the attack outcome is not represented by existing heads.\n\n"
            "[Derived reuse example]\n"
            "Good:\n"
            "  floodCommands(Att, Comp) :-\n"
            "      replayCmd(Att, Comp).\n\n"
            "Bad:\n"
            "  floodCommands(Att, Comp) :-\n"
            "      canUseRFTransmitter(Att, RFNode),\n"
            "      canCaptureUplinkFrames(Att, Comp),\n"
            "      linkCapable(RFNode, Comp, uplink, frame),\n"
            "      spaceProtocolInfo(Comp, uplink, _, Proto, _).\n\n"
            "### Step C: Generate rules\n"
            "Generate only interaction_rule/2 clauses for the target technique. Use one "
            "rule per materially distinct attack path. Keep rule bodies minimal and "
            "connected to the provided context. Output Prolog only in a code block."
        )
        return "\n".join(parts)

    def _build_cross_technique_info(self, technique: Technique) -> str:
        """Build keyword-based cross-technique evidence text."""
        if not self.all_techniques:
            return ""

        name_lower = technique.name.lower()
        keywords = [w.lower() for w in name_lower.split() if len(w) >= 3]
        keywords.append(name_lower)

        parts = []
        found_refs = []

        for other in self.all_techniques:
            if other.id == technique.id:
                continue

            sub_descs = []
            for sub in other.sub_techniques:
                if sub.description:
                    sub_descs.append((sub.id, sub.description))

            all_descs = [(other.id, other.description or "")]
            all_descs.extend(sub_descs)

            for src_id, src_desc in all_descs:
                if not src_desc:
                    continue
                src_lower = src_desc.lower()

                matched_kws = [kw for kw in keywords if kw in src_lower]
                if not matched_kws:
                    continue

                sentences = [s.strip() for s in src_desc.replace('\n', ' ').split('.')
                             if s.strip()]
                relevant = []
                for sent in sentences:
                    if any(kw in sent.lower() for kw in matched_kws):
                        relevant.append(sent.strip() + ".")

                if relevant:
                    found_refs.append({
                        "technique_id": other.id,
                        "technique_name": other.name,
                        "source_id": src_id,
                        "matched_keywords": matched_kws,
                        "evidence": relevant[:3],
                    })

        if not found_refs:
            return ""

        parts.append("### SPARTA description-based cross-reference:\n")

        for ref in found_refs[:10]:
            parts.append(
                f"**{ref['technique_id']} ({ref['technique_name']})** "
                f"[source: {ref['source_id']}]"
            )
            for ev in ref["evidence"]:
                parts.append(f'  Evidence: "{ev}"')

            orig = self.original_parsed
            ref_rules = []
            for sid, rules in orig.sparta_id_to_rules.items():
                if sid == ref["technique_id"] or sid.startswith(ref["technique_id"] + "."):
                    ref_rules.extend(rules)

            if ref_rules:
                tech_preds: set[str] = set()
                for tsid, trules in orig.sparta_id_to_rules.items():
                    if tsid == technique.id or tsid.startswith(technique.id + "."):
                        for tr in trules:
                            tech_preds.add(tr.head_predicate)

                parts.append("   Existing rules:")
                for r in ref_rules[:3]:
                    body_short = ", ".join(r.body_predicates[:5])
                    parts.append(
                        f"    {r.sparta_id}: {r.head_predicate}(...) :- {body_short}"
                    )
                    used = tech_preds & set(r.body_predicates)
                    if used:
                        parts.append(
                            f"    -> postcondition hint: consumes {used}; "
                            "the target may need to produce a matching head predicate"
                        )
            parts.append("")

        return "\n".join(parts)

    def _build_context_twotrack(
        self,
        technique: Technique,
        cross_refs: list | None = None,
        cross_ref_ids: list[str] | None = None,
    ) -> str:
        """Build contextual rule summaries for the generation prompt."""
        parts: list[str] = []

        parsed_heads = {r.head_predicate for r in self.parsed.rules}
        chain_text = self.chain_map_loader.get_neighbor_chain(
            technique.id, excluded_predicates=None, parsed_heads=parsed_heads
        )
        if chain_text:
            parts.append(f"\n## Attack chain map")
            parts.append(chain_text)
            parts.append(
                "\nUse this chain map to choose body predicates that connect to upstream "
                "preconditions and heads that downstream rules can consume."
            )

        if cross_refs is None and self.cross_ref:
            cross_refs = self.cross_ref.find_related(technique)
        if cross_ref_ids is None and cross_refs:
            cross_ref_ids = list({r.source_technique_id for r in cross_refs})
        if cross_ref_ids is None:
            cross_ref_ids = []

        if cross_refs:
            cross_text = self.cross_ref.format_for_prompt(
                technique, cross_refs, self.original_parsed
            )
            parts.append(f"\n## SPARTA cross-reference evidence")
            parts.append(cross_text)
            parts.append(
                "\nUse cross-reference evidence only as context. Do not generate rules for "
                "other techniques inside the target technique."
            )

        all_summaries = self.summary_builder.build_all()
        if all_summaries:
            summary_text = self.summary_builder.format_summary_text(all_summaries)
            parts.append(f"\n## Existing rule summaries ({len(all_summaries)})")
            parts.append(summary_text)

        related_rules = self._select_related_rules(
            technique, cross_ref_ids, max_rules=40
        )
        if related_rules:
            parts.append(f"\n## Related full rules ({len(related_rules)})")
            for rule in related_rules:
                parts.append(f"```prolog\n{rule.raw_text}\n```")

        return "\n".join(parts)


    def _collect_candidate_body_slots(
        self,
        technique: Technique,
        cross_ref_ids: list[str] | None = None,
    ) -> list[CandidateBodySlot]:
        """Rank likely reusable body-slot predicates."""
        scores: dict[str, float] = {}
        reasons: dict[str, list[str]] = {}

        def _add(name: str, pts: float, reason: str):
            scores[name] = scores.get(name, 0) + pts
            reasons.setdefault(name, []).append(reason)

        target_sids: set[str] = set()
        target_heads: set[str] = set()
        for sid, rules in self.original_parsed.sparta_id_to_rules.items():
            if sid == technique.id or sid.startswith(technique.id + "."):
                target_sids.add(sid)
                for r in rules:
                    target_heads.add(r.head_predicate)

        orig_head_to_rules: dict[str, list[ExistingRule]] = {}
        for rule in self.original_parsed.rules:
            orig_head_to_rules.setdefault(rule.head_predicate, []).append(rule)

        _UMBRELLA_THRESHOLD = 3
        head_family_count: dict[str, int] = {}
        for hp, hp_rules in orig_head_to_rules.items():
            families = {r.sparta_id.split(".")[0] for r in hp_rules if r.sparta_id}
            head_family_count[hp] = len(families)

        target_families = {s.split(".")[0] for s in target_sids}

        seen_sibling: set[str] = set()
        sorted_heads = sorted(target_heads,
                              key=lambda h: head_family_count.get(h, 0))
        for head in sorted_heads:
            is_umbrella = head_family_count.get(head, 0) > _UMBRELLA_THRESHOLD
            sibling_score = 1.0 if is_umbrella else 5.0
            reason = "umbrella-head sibling" if is_umbrella else "same-head sibling evidence"
            for rule in orig_head_to_rules.get(head, []):
                if rule.sparta_id and rule.sparta_id.split(".")[0] in target_families:
                    continue
                for bp in rule.body_predicates:
                    if bp not in seen_sibling:
                        seen_sibling.add(bp)
                        _add(bp, sibling_score, reason)

        # ── 2. chain map upstream head ──
        parsed_heads = {r.head_predicate for r in self.parsed.rules}
        upstream = self.chain_map_loader.get_upstream_head_predicates(
            technique.id, parsed_heads=parsed_heads,
        )
        for pred in upstream:
            _add(pred, 3.0, "chain-map upstream")

        # ── 3. related rules body predicate ──
        if cross_ref_ids is None:
            cross_ref_ids = []
            if self.cross_ref:
                refs = self.cross_ref.find_related(technique)
                cross_ref_ids = list({r.source_technique_id for r in refs})

        related = self._select_related_rules(technique, cross_ref_ids, max_rules=40)
        seen_related: set[str] = set()
        for rule in related:
            for bp in rule.body_predicates:
                if bp not in seen_related:
                    seen_related.add(bp)
                    _add(bp, 3.0, "related-rule body")

        # ── 4. cross-ref head ──
        seen_crossref: set[str] = set()
        if self.cross_ref and cross_ref_ids:
            for ref_id in cross_ref_ids[:10]:
                for sid, rules in self.original_parsed.sparta_id_to_rules.items():
                    if sid == ref_id or sid.startswith(ref_id + "."):
                        for r in rules:
                            if r.head_predicate not in seen_crossref:
                                seen_crossref.add(r.head_predicate)
                                _add(r.head_predicate, 2.0, "cross-ref head")

        # ── 5. description keyword overlap ──
        tech_keywords: set[str] = set()
        for text in [technique.name, technique.description or ""] + \
                     [s.description or "" for s in (technique.sub_techniques or [])]:
            for w in re.findall(r'[A-Za-z]+', text):
                w_lower = w.lower()
                if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS:
                    tech_keywords.add(w_lower)

        if tech_keywords:
            pred_kw_index = get_predicate_keywords()
            seen_desc: set[str] = set()
            for pred_name, pred_kws in pred_kw_index.items():
                if pred_name in seen_desc:
                    continue
                overlap = 0
                matched: set[str] = set()
                for tk in tech_keywords:
                    if tk in matched:
                        continue
                    for pk in pred_kws:
                        if tk == pk or (len(tk) >= 4 and len(pk) >= 4 and
                                        (tk.startswith(pk) or pk.startswith(tk))):
                            overlap += 1
                            matched.add(tk)
                            break
                if overlap >= 2:
                    seen_desc.add(pred_name)
                    _add(pred_name, 2.0, "description keyword overlap")
                elif overlap == 1:
                    seen_desc.add(pred_name)
                    _add(pred_name, 1.0, "description keyword overlap")

        from .predicate_dict import CAPABILITY_FAMILIES
        direct_preds = set(scores.keys())
        for pred in direct_preds:
            for family_name, members in CAPABILITY_FAMILIES.items():
                if pred in members:
                    base = scores[pred]
                    expand_count = 0
                    for member in members:
                        if member != pred and member not in direct_preds and expand_count < 3:
                            _add(member, max(base - 1.0, 1.0), f"family={family_name} of {pred}")
                            expand_count += 1

        derived_index = {d.name: d.arity for d in self.parsed.derived}
        candidates = []
        for name, score in scores.items():
            if name not in derived_index:
                continue
            if name in target_heads:
                continue
            candidates.append(CandidateBodySlot(
                name=name,
                arity=derived_index[name],
                score=score,
                reasons=tuple(reasons.get(name, [])[:3]),
            ))

        candidates.sort(key=lambda c: (-c.score, c.name))
        return candidates[:8]

    def _infer_consumer_mode(self, candidates: list[CandidateBodySlot]) -> bool:
        """Return True when candidate evidence suggests consumer-style generation."""
        return sum(1 for c in candidates if c.score >= 3.0) >= 2

    def _format_candidate_shortlist(
        self,
        candidates: list[CandidateBodySlot],
        consumer_mode: bool,
    ) -> str:
        """Format candidate body-slot predicates for the generation prompt."""
        if not candidates:
            return ""

        parts: list[str] = []

        if consumer_mode:
            parts.append(
                "[Consumer-mode active - STRICT]\n"
                "This technique primarily consumes outputs from other techniques.\n\n"
                "MANDATORY rules:\n"
                "- DO NOT invent new intermediate derived predicates "
                "(e.g. *Opportunity, *Path, *Foothold, *Capability).\n"
                "- DO NOT expand shortlist candidates into their primitive definitions.\n"
                "- Reuse existing derived predicates from the shortlist as body slots.\n"
                "- If an existing head predicate already used in the ruleset "
                "fits the technique's effect, reuse it; do not create a synonym.\n"
                "- Keep rules concise: head plus 1-3 body predicates.\n"
            )

        parts.append("## Relevant body-slot candidates (priority use)\n")
        parts.append(
            "The following existing derived predicates are likely reusable as body slots\n"
            "for this technique. Prefer these before expanding into primitive bundles.\n"
        )

        all_desc = get_predicate_descriptions()
        for c in candidates:
            key = f"{c.name}/{c.arity}"
            desc = all_desc.get(key, f"{c.name}/{c.arity}")
            reason_str = ", ".join(c.reasons)
            parts.append(f"- {desc} [score: {c.score:.0f}, {reason_str}]")

        if consumer_mode:
            parts.append(
                "\nUsage (consumer-mode):\n"
                "1. Use shortlist candidates directly as body slots.\n"
                "2. Do not include both a candidate and the primitives it derives from.\n"
                "3. If none of the shortlist candidates fit, check the derived list "
                "for predicates that belong to the same tactic or are referenced "
                "by cross-ref related techniques.\n"
                "4. For head predicates: prefer heads already present in the ruleset "
                "over inventing new ones.\n"
                "5. Do NOT fall back to primitives or invent new predicates.\n"
            )
        else:
            parts.append(
                "\nUsage:\n"
                "1. If a candidate semantically matches the needed precondition, use it directly.\n"
                "2. Do not include both a candidate and the primitives it derives from in the same rule.\n"
                "3. If sibling or related rules keep the same head and vary the body slot, "
                "prefer that pattern.\n"
                "4. Fall back to primitive-level predicates only when none of these candidates fits.\n"
            )
        return "\n".join(parts)

    def _select_related_rules(
        self,
        technique: Technique,
        cross_ref_ids: list[str],
        max_rules: int = 40,
    ) -> list[ExistingRule]:
        """Select compact full-rule context related to the target technique."""
        selected: list[ExistingRule] = []
        seen_starts: set[int] = set()

        def _add(rule: ExistingRule) -> bool:
            if rule.line_start in seen_starts:
                return False
            if len(selected) >= max_rules:
                return False
            selected.append(rule)
            seen_starts.add(rule.line_start)
            return True

        head_to_rules: dict[str, list[ExistingRule]] = {}
        for rule in self.parsed.rules:
            head_to_rules.setdefault(rule.head_predicate, []).append(rule)

        all_tactic_rules: list[ExistingRule] = []
        all_tactic_body_preds: set[str] = set()
        all_tactic_head_preds: set[str] = set()
        for rule in self.parsed.rules:
            if not rule.sparta_id:
                continue
            rule_tactic = rule.sparta_id.split("-")[0] if "-" in rule.sparta_id else ""
            if rule_tactic == technique.tactic.value:
                all_tactic_rules.append(rule)
                all_tactic_body_preds.update(rule.body_predicates)
                all_tactic_head_preds.add(rule.head_predicate)

        if cross_ref_ids:
            for rule in self.parsed.rules:
                if not rule.sparta_id:
                    continue
                for tid in cross_ref_ids:
                    if rule.sparta_id == tid or rule.sparta_id.startswith(tid + "."):
                        _add(rule)
                        break

        seed_limit = 15
        seed_rules: list[ExistingRule] = []
        for rule in all_tactic_rules:
            if len(seed_rules) >= seed_limit:
                break
            if _add(rule):
                seed_rules.append(rule)

        seed_body_preds = all_tactic_body_preds
        seed_head_preds = all_tactic_head_preds

        chain1_rules: list[ExistingRule] = []
        for pred in seed_body_preds:
            for rule in head_to_rules.get(pred, []):
                if _add(rule):
                    chain1_rules.append(rule)

        for rule in self.parsed.rules:
            if rule.line_start in seen_starts:
                continue
            if seed_head_preds & set(rule.body_predicates):
                _add(rule)

        chain1_body_preds: set[str] = set()
        for r in chain1_rules:
            chain1_body_preds.update(r.body_predicates)
        chain1_body_preds -= seed_body_preds

        for pred in chain1_body_preds:
            for rule in head_to_rules.get(pred, []):
                _add(rule)

        return selected


    def _postprocess(self, raw_output: str, technique: Technique,
                     decisions: list[SubTechDecision]) -> GeneratedRule:
        """Validate and normalize a generated Prolog response."""
        errors: list[str] = []

        prolog_text = self._extract_code(raw_output)
        if not prolog_text:
            errors.append("no Prolog code block or interaction_rule found")
            return GeneratedRule(
                technique_id=technique.id,
                prolog_text=raw_output,
                new_primitives=[],
                new_derived=[],
                new_tabled=[],
                target_section=technique.tactic,
                validation_errors=errors,
                sub_decisions=decisions,
            )

        new_primitives = [
            f"{m.group(1)}/{m.group(2)}"
            for m in _NEW_PRIMITIVE_RE.finditer(prolog_text)
        ]
        new_derived = [
            f"{m.group(1)}/{m.group(2)}"
            for m in _NEW_DERIVED_RE.finditer(prolog_text)
        ]
        new_tabled = [
            f"{m.group(1)}/{m.group(2)}"
            for m in _NEW_TABLED_RE.finditer(prolog_text)
        ]

        if "interaction_rule" not in prolog_text:
            errors.append("no interaction_rule found")

        paren_err = self._check_balanced_parens(prolog_text)
        if paren_err:
            errors.append(f" : {paren_err}")

        desc_errors = self._check_rule_descs(prolog_text, technique)
        errors.extend(desc_errors)

        pred_errors = self._check_predicates(prolog_text)
        errors.extend(pred_errors)

        conf_errors = self._check_confidence(prolog_text)
        errors.extend(conf_errors)

        return GeneratedRule(
            technique_id=technique.id,
            prolog_text=prolog_text,
            new_primitives=new_primitives,
            new_derived=new_derived,
            new_tabled=new_tabled,
            target_section=technique.tactic,
            validation_errors=errors,
            sub_decisions=decisions,
        )

    def _extract_code(self, raw: str) -> str:
        """Extract Prolog code from fenced or inline LLM output."""
        matches = _CODE_BLOCK_RE.findall(raw)
        if matches:
            return "\n\n".join(matches).strip()

        blocks = []
        for m in re.finditer(r"((?:%[^\n]*\n[\n]*)*interaction_rule\s*\()", raw):
            start = m.start()
            depth = 0
            j = m.end() - 1
            end = None
            text = raw
            while j < len(text):
                ch = text[j]
                if ch == "'":
                    j += 1
                    while j < len(text):
                        if text[j] == "'":
                            if j + 1 < len(text) and text[j + 1] == "'":
                                j += 2
                            else:
                                break
                        j += 1
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        end = j + 1
                        break
                j += 1
            if end is not None:
                if end < len(text) and text[end] == ".":
                    end += 1
                blocks.append(text[start:end])

        return "\n\n".join(blocks).strip() if blocks else ""

    def _check_balanced_parens(self, text: str) -> str:
        """Return a validation message when brackets are unbalanced."""
        stack: list[str] = []
        in_quote = False
        i = 0
        while i < len(text):
            ch = text[i]
            if ch == "'" and not in_quote:
                in_quote = True
            elif ch == "'" and in_quote:
                if i + 1 < len(text) and text[i + 1] == "'":
                    i += 2
                    continue
                in_quote = False
            elif not in_quote:
                if ch == "%":
                    while i < len(text) and text[i] != "\n":
                        i += 1
                    i += 1
                    continue
                if ch in _PAREN_PAIRS:
                    stack.append(ch)
                elif ch in _PAREN_PAIRS.values():
                    if not stack:
                        return f"unexpected closing bracket '{ch}'"
                    opener = stack.pop()
                    expected = _PAREN_PAIRS[opener]
                    if ch != expected:
                        return f"'{opener}' expected '{expected}', got '{ch}'"
            i += 1

        if stack:
            return f"unclosed brackets: {''.join(stack)}"
        return ""

    def _check_rule_descs(self, text: str, technique: Technique) -> list[str]:
        """Validate rule_desc id and character constraints."""
        errors = []
        for m in re.finditer(r"rule_desc\(\s*'([^']*)'\s*,", text):
            desc = m.group(1)
            id_match = re.match(
                r"^(EXF|EX|PER|DE|LM|IA|RD|REC|IMP)\s+\d{4}",
                desc
            )
            if not id_match:
                errors.append(f"rule_desc SPARTA ID : '{desc[:50]}'")

            invalid = _RULE_DESC_INVALID_RE.findall(desc)
            if invalid:
                unique_invalid = set(invalid)
                errors.append(
                    f"rule_desc   : {unique_invalid} in '{desc[:50]}'"
                )
        return errors

    def _check_predicates(self, text: str) -> list[str]:
        """Validate that generated predicates are declared or known."""
        errors = []
        known = {p.name for p in self.parsed.primitives}
        known.update(p.name for p in self.parsed.derived)

        new_declared = set()
        for m in _NEW_PRIMITIVE_RE.finditer(text):
            known.add(m.group(1))
            new_declared.add(m.group(1))
        for m in _NEW_DERIVED_RE.finditer(text):
            known.add(m.group(1))
            new_declared.add(m.group(1))

        for rule_m in re.finditer(
            r"interaction_rule\s*\(\s*\((.+?)\)\s*,\s*rule_desc",
            text, re.DOTALL
        ):
            inner = rule_m.group(1)
            if ":-" not in inner:
                continue
            head_part, body_part = inner.split(":-", 1)

            head_m = re.match(r"\s*(\w+)\s*\(", head_part)
            if head_m:
                head_pred = head_m.group(1)
                if head_pred not in known and head_pred not in new_declared:
                    errors.append(
                        f"head predicate '{head_pred}' derived "
                        "is not declared"
                    )

            # body predicates
            body_preds = re.findall(r"(\w+)\s*\(", body_part)
            for pred in body_preds:
                if pred not in known and pred not in ("not", "is"):
                    errors.append(f"   predicate: {pred}")

        return list(dict.fromkeys(errors))

    def _check_confidence(self, text: str) -> list[str]:
        """Validate rule confidence values."""
        errors = []
        for m in re.finditer(r"rule_desc\(\s*'[^']*'\s*,\s*([0-9.]+)\s*\)", text):
            try:
                conf = float(m.group(1))
                if conf < 0.0 or conf > 1.0:
                    errors.append(f"confidence  : {conf}")
            except ValueError:
                errors.append(f"confidence  : {m.group(1)}")
        return errors


    def _retry_on_failure(self, technique: Technique,
                          decisions: list[SubTechDecision],
                          errors: list[str]) -> GeneratedRule:
        """Retry generation after adding validation feedback."""
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_generation_prompt(technique, decisions)

        error_msg = "\n".join(f"  - {e}" for e in errors)
        user_prompt += (
            f"\n\n[Validation errors from the previous attempt]\n{error_msg}\n"
            "Regenerate the Prolog and fix every listed error."
        )

        logger.info("Retrying generation for %s after validation warnings", technique.id)
        raw = self.backend.generate(system_prompt, user_prompt)
        return self._postprocess(raw, technique, decisions)


    def generate_pass2_rules(
        self,
        affected: AffectedTechnique,
        source_technique_id: str,
        new_heads: set[str],
    ) -> GeneratedRule:
        """Generate follow-up rules for techniques affected by new heads."""
        system_prompt = self._build_pass2_system_prompt(source_technique_id, new_heads)
        user_prompt = self._build_pass2_user_prompt(affected, new_heads)
        raw_output = self.backend.generate(system_prompt, user_prompt)
        result = self._postprocess_pass2(raw_output, affected)

        if result.validation_errors:
            logger.warning("Pass 2 validation warnings for %s: %s",
                           affected.technique_id, result.validation_errors)
        return result

    def _build_pass2_system_prompt(
        self, source_technique_id: str, new_heads: set[str],
    ) -> str:
        """Build the system prompt for pass-2 affected-technique generation."""
        prim_list = "\n".join(
            f"  {p.name}/{p.arity}" for p in self.parsed.primitives
        )
        deriv_list = "\n".join(
            f"  {p.name}/{p.arity}" for p in self.parsed.derived
        )
        pred_desc = predicate_dict_prompt()

        new_heads_str = ", ".join(sorted(new_heads))

        return (
            "You are a Prolog rule maintainer for the SatVAL satellite attack-graph framework.\n"
            "Pass 1 generated new head predicate(s) that may need to be consumed by another "
            "SPARTA technique. Generate only the affected technique rules needed to connect "
            "that new output into existing attack-chain logic.\n\n"
            "Use this exact rule shape:\n"
            "interaction_rule(\n"
            "  (Head :-\n"
            "      Body1,\n"
            "      Body2,\n"
            "      Body3),\n"
            "  rule_desc('EX 0001 01 Description text', Confidence)\n"
            ").\n\n"
            "Constraints:\n"
            "1. Preserve the affected technique's existing head semantics where possible.\n"
            "2. Replace or augment relevant body slots with the new predicate(s) from Pass 1.\n"
            "3. Do not regenerate the source technique's rules.\n"
            "4. Use only declared predicates unless a genuinely new concept is required.\n"
            "5. If you introduce a new predicate, list it before the rules using comments:\n"
            "   % NEW_PRIMITIVE: name/arity\n"
            "   % NEW_DERIVED: name/arity\n"
            "   % NEW_TABLED: name/arity\n"
            "6. Output only Prolog inside a ```prolog code block.\n\n"
            f"Pass 1 source technique: {source_technique_id}\n"
            f"New Pass 1 head predicates: {new_heads_str}\n\n"
            f"[Predicate descriptions]\n{pred_desc}\n\n"
            f"[Available primitive predicates]\n{prim_list}\n\n"
            f"[Available derived predicates]\n{deriv_list}"
        )

    def _build_pass2_user_prompt(
        self, affected: AffectedTechnique, new_heads: set[str],
    ) -> str:
        """Build the user prompt for pass-2 affected-technique generation."""
        all_descs = get_predicate_descriptions()

        lines = [
            f"[Affected technique]\n"
            f"ID: {affected.technique_id}\n"
            f"Name: {affected.technique_name}\n",
        ]

        lines.append("Existing affected rules:")
        for rule in affected.affected_rules:
            lines.append(rule.raw_text)
        lines.append("")

        lines.append("New head predicates from Pass 1:")
        for head in sorted(new_heads):
            desc = all_descs.get(f"{head}/2", all_descs.get(f"{head}/3", ""))
            if desc:
                lines.append(f"  - {head}: {desc}")
            else:
                lines.append(f"  - {head}")
        lines.append("")

        lines.append("Detection context:")
        lines.append(f"  detection signal: {affected.detection_signal}")
        lines.append(f"  anchor predicate: {', '.join(sorted(affected.anchor_predicates))}")
        lines.append(f"  matched body predicate: "
                      f"{', '.join(sorted(affected.matched_body_predicates))}")
        if affected.family_name:
            lines.append(f"  capability family: {affected.family_name}")
        lines.append(f"  confidence: {affected.confidence}")
        lines.append("")

        lines.append("Task:")
        lines.append(
            f"Update or add rules so the affected technique can consume body predicate(s) "
            f"{', '.join(sorted(affected.matched_body_predicates))} "
            f"or anchor predicate(s) {', '.join(sorted(affected.anchor_predicates))}."
        )
        lines.append("Keep existing rule intent where possible. Output only Prolog.")

        return "\n".join(lines)

    def _postprocess_pass2(
        self, raw_output: str, affected: AffectedTechnique,
    ) -> GeneratedRule:
        """Validate and normalize a pass-2 response."""
        errors: list[str] = []

        has_code_fence = bool(re.search(r"```(?:prolog|Prolog)?", raw_output))
        prolog_text = self._extract_code(raw_output)
        if not prolog_text and not has_code_fence:
            errors.append("no Prolog code block or interaction_rule found")
            return GeneratedRule(
                technique_id=affected.technique_id,
                prolog_text=raw_output,
                new_primitives=[],
                new_derived=[],
                new_tabled=[],
                target_section=self._resolve_tactic_from_affected(affected),
                validation_errors=errors,
                sub_decisions=[],
            )
        if not prolog_text:
            return GeneratedRule(
                technique_id=affected.technique_id,
                prolog_text="",
                new_primitives=[],
                new_derived=[],
                new_tabled=[],
                target_section=self._resolve_tactic_from_affected(affected),
                validation_errors=[],
                sub_decisions=[],
            )

        new_primitives = [
            f"{m.group(1)}/{m.group(2)}"
            for m in _NEW_PRIMITIVE_RE.finditer(prolog_text)
        ]
        new_derived = [
            f"{m.group(1)}/{m.group(2)}"
            for m in _NEW_DERIVED_RE.finditer(prolog_text)
        ]
        new_tabled = [
            f"{m.group(1)}/{m.group(2)}"
            for m in _NEW_TABLED_RE.finditer(prolog_text)
        ]

        if prolog_text.strip() and "interaction_rule" not in prolog_text:
            errors.append("no interaction_rule found")

        if prolog_text.strip():
            paren_err = self._check_balanced_parens(prolog_text)
            if paren_err:
                errors.append(f" : {paren_err}")

        if prolog_text.strip():
            target_section = self._resolve_tactic_from_affected(affected)
            _dummy_tech = Technique(
                id=affected.technique_id,
                name=affected.technique_name,
                tactic=target_section,
                description="",
            )
            desc_errors = self._check_rule_descs(prolog_text, _dummy_tech)
            errors.extend(desc_errors)
        else:
            target_section = self._resolve_tactic_from_affected(affected)

        if prolog_text.strip():
            pred_errors = self._check_predicates(prolog_text)
            errors.extend(pred_errors)

        if prolog_text.strip():
            conf_errors = self._check_confidence(prolog_text)
            errors.extend(conf_errors)

        return GeneratedRule(
            technique_id=affected.technique_id,
            prolog_text=prolog_text,
            new_primitives=new_primitives,
            new_derived=new_derived,
            new_tabled=new_tabled,
            target_section=target_section,
            validation_errors=errors,
            sub_decisions=[],
        )

    def _resolve_tactic_from_affected(
        self, affected: AffectedTechnique,
    ) -> Tactic:
        """Resolve the tactic for an affected-technique pass-2 result."""
        for source in [
            affected.affected_rules[0].sparta_id if affected.affected_rules else None,
            affected.technique_id,
        ]:
            if source and "-" in source:
                base = source.split(".")[0] if "." in source else source
                tactic_str = base.split("-")[0]
                try:
                    return Tactic(tactic_str)
                except ValueError:
                    pass
        return Tactic.EX
