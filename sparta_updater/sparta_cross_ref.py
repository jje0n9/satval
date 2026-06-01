"""Cross-reference SPARTA techniques by description keywords."""

import math
import re

from .config import CROSS_REF_STOPWORDS
from .models import CrossReference, ParsedRulesFile, Technique


class SpartaCrossRef:
    """Find technique relationships from SPARTA descriptions."""

    def __init__(self, all_techniques: list[Technique]):
        self.all_techniques = all_techniques
        self._idf_cache: dict[str, float] | None = None

    def find_related(self, target: Technique) -> list[CrossReference]:
        """Return related techniques ranked by keyword overlap."""
        idf_keywords = self._extract_keywords_idf(target)
        if not idf_keywords:
            return []

        kw_idf: dict[str, float] = {kw: score for kw, score in idf_keywords}
        keywords = list(kw_idf.keys())

        target_name_words = {
            w.lower() for w in re.findall(r"[A-Za-z]+", target.name)
            if len(w) >= 3
        }
        target_full_name = target.name.lower()

        refs: list[tuple[float, CrossReference]] = []

        for other in self.all_techniques:
            if other.id == target.id:
                continue

            matches = self._search_sentences(other, keywords)
            for source_id, sentences, matched_kws in matches:
                score = sum(kw_idf.get(kw, 0.0) for kw in matched_kws)

                other_name_lower = other.name.lower()
                if target_full_name in other_name_lower or other_name_lower in target_full_name:
                    score += 3.0
                else:
                    name_overlap = target_name_words & {
                        w.lower() for w in re.findall(r"[A-Za-z]+", other.name)
                        if len(w) >= 3
                    }
                    if name_overlap:
                        score += 1.5 * len(name_overlap)

                sub_id = source_id if source_id != other.id else None
                refs.append((score, CrossReference(
                    source_technique_id=other.id,
                    source_technique_name=other.name,
                    source_sub_id=sub_id,
                    matched_keywords=matched_kws,
                    evidence_sentences=sentences[:3],
                )))

        refs.sort(key=lambda x: -x[0])
        return [ref for _, ref in refs]

    def _extract_keywords(self, technique: Technique) -> list[str]:
        """Extract descriptive keywords for a technique."""
        words: list[str] = []

        name_words = re.findall(r"[A-Za-z]+", technique.name)
        for w in name_words:
            w_lower = w.lower()
            if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS:
                words.append(w_lower)

        if technique.description:
            desc_words = re.findall(r"[A-Za-z]+", technique.description)
            freq: dict[str, int] = {}
            for w in desc_words:
                w_lower = w.lower()
                if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS:
                    freq[w_lower] = freq.get(w_lower, 0) + 1
            for w, count in sorted(freq.items(), key=lambda x: -x[1]):
                if count >= 2 and w not in words:
                    words.append(w)

        full_name = technique.name.lower()
        if full_name not in words and len(full_name) >= 3:
            words.append(full_name)

        return words

    def _compute_idf(self) -> dict[str, float]:
        """Compute IDF weights across the technique corpus."""
        if self._idf_cache is not None:
            return self._idf_cache

        n = len(self.all_techniques)
        if n == 0:
            self._idf_cache = {}
            return self._idf_cache

        df: dict[str, int] = {}
        for tech in self.all_techniques:
            doc_words: set[str] = set()
            for w in re.findall(r"[A-Za-z]+", tech.name):
                w_lower = w.lower()
                if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS:
                    doc_words.add(w_lower)
            if tech.description:
                for w in re.findall(r"[A-Za-z]+", tech.description):
                    w_lower = w.lower()
                    if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS:
                        doc_words.add(w_lower)
            for sub in tech.sub_techniques:
                if sub.description:
                    for w in re.findall(r"[A-Za-z]+", sub.description):
                        w_lower = w.lower()
                        if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS:
                            doc_words.add(w_lower)
            for word in doc_words:
                df[word] = df.get(word, 0) + 1

        self._idf_cache = {
            word: math.log(n / count) + 1.0 for word, count in df.items()
        }
        return self._idf_cache

    def _extract_keywords_idf(
        self, technique: Technique, top_k: int = 15
    ) -> list[tuple[str, float]]:
        """Extract top IDF-weighted keywords."""
        idf = self._compute_idf()
        scored: list[tuple[str, float]] = []
        seen: set[str] = set()

        max_idf = max(idf.values()) if idf else 1.0

        name_words = re.findall(r"[A-Za-z]+", technique.name)
        for w in name_words:
            w_lower = w.lower()
            if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS and w_lower not in seen:
                seen.add(w_lower)
                scored.append((w_lower, idf.get(w_lower, max_idf)))

        if technique.description:
            desc_words = re.findall(r"[A-Za-z]+", technique.description)
            freq: dict[str, int] = {}
            for w in desc_words:
                w_lower = w.lower()
                if len(w_lower) >= 3 and w_lower not in CROSS_REF_STOPWORDS:
                    freq[w_lower] = freq.get(w_lower, 0) + 1
            desc_scored = [
                (w, count * idf.get(w, max_idf))
                for w, count in freq.items()
                if count >= 2 and w not in seen
            ]
            desc_scored.sort(key=lambda x: -x[1])
            for w, score in desc_scored:
                if len(scored) >= top_k:
                    break
                seen.add(w)
                scored.append((w, score))

        full_name = technique.name.lower()
        if full_name not in seen and len(full_name) >= 3:
            seen.add(full_name)
            scored.append((full_name, idf.get(full_name, max_idf)))

        return scored

    def _search_sentences(
        self,
        technique: Technique,
        keywords: list[str],
    ) -> list[tuple[str, list[str], list[str]]]:
        """Find sentences containing any target keyword."""
        results: list[tuple[str, list[str], list[str]]] = []

        sources: list[tuple[str, str]] = []
        if technique.description:
            sources.append((technique.id, technique.description))
        for sub in technique.sub_techniques:
            if sub.description:
                sources.append((sub.id, sub.description))

        for src_id, src_desc in sources:
            src_lower = src_desc.lower()

            matched_kws = [kw for kw in keywords if kw in src_lower]
            if not matched_kws:
                continue

            sentences = [
                s.strip() for s in src_desc.replace("\n", " ").split(".")
                if s.strip()
            ]
            relevant: list[str] = []
            for sent in sentences:
                if any(kw in sent.lower() for kw in matched_kws):
                    relevant.append(sent.strip() + ".")

            if relevant:
                results.append((src_id, relevant[:3], matched_kws))

        return results

    def format_for_prompt(
        self,
        target: Technique,
        refs: list[CrossReference],
        parsed: ParsedRulesFile,
    ) -> str:
        """Format cross-reference evidence for the LLM prompt."""
        if not refs:
            return ""

        parts: list[str] = []
        parts.append("### SPARTA description-based cross-reference:\n")

        target_heads: set[str] = set()
        for sid, rules in parsed.sparta_id_to_rules.items():
            if sid == target.id or sid.startswith(target.id + "."):
                for r in rules:
                    target_heads.add(r.head_predicate)

        for ref in refs[:10]:
            sub_info = f" [source: {ref.source_sub_id}]" if ref.source_sub_id else ""
            parts.append(
                f"**{ref.source_technique_id} ({ref.source_technique_name})**"
                f"{sub_info}"
            )
            parts.append(f"  Keywords: {', '.join(ref.matched_keywords[:5])}")
            for ev in ref.evidence_sentences:
                parts.append(f'  Evidence: "{ev}"')

            ref_rules = []
            for sid, rules in parsed.sparta_id_to_rules.items():
                if sid == ref.source_technique_id or sid.startswith(ref.source_technique_id + "."):
                    ref_rules.extend(rules)

            if ref_rules:
                parts.append("  Existing rules:")
                for r in ref_rules[:3]:
                    body_short = ", ".join(r.body_predicates[:5])
                    parts.append(
                        f"    {r.sparta_id}: {r.head_predicate}(...) :- {body_short}"
                    )
                    used = target_heads & set(r.body_predicates)
                    if used:
                        parts.append(
                            f"    -> postcondition hint: this rule consumes {used}; "
                            "the target technique may need to produce a matching head predicate"
                        )
            parts.append("")

        return "\n".join(parts)
