"""Interactive review and application workflow for generated rules."""

import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from . import config as _config
from .chain_map_builder import atom_signature, source_rule_id
from .parser import RulesParser
from .schema import declared_signatures, predicate_errors
from .models import (
    ApplyResult, GeneratedRule, ParsedRulesFile,
    ReviewAction, ReviewedRule, SubTechDecision, Tactic,
)

_PRIMITIVE_DECL_RE = re.compile(r"primitive\((\w+)\(([^)]*)\)\)")
_DERIVED_DECL_RE = re.compile(r"derived\((\w+)\(([^)]*)\)\)")
_TABLED_DECL_RE = re.compile(r":-\s*table\s+(\w+)/(\d+)")


class Reviewer:
    """Review generated rules and insert accepted rules into the rule file."""

    def __init__(self, console: Console, rules_path: Path | None = None):
        self.console = console
        self.rules_path = rules_path if rules_path is not None else _config.RULES_FILE


    def review_analysis(
        self,
        technique_id: str,
        decisions: list[SubTechDecision],
    ) -> list[SubTechDecision]:
        """Interactively review sub-technique handling decisions."""
        if len(decisions) <= 1:
            return decisions

        self.console.print(
            f"\n[bold cyan]Step 1: review sub-technique handling for "
            f"{technique_id}[/bold cyan]"
        )

        table = Table(title="Sub-technique handling", show_lines=True)
        table.add_column("#", style="dim", width=3)
        table.add_column("Sub ID", style="bold")
        table.add_column("Mode", justify="center")
        table.add_column("Reason")

        for i, d in enumerate(decisions, 1):
            mode = "[green]individual[/green]" if d.handle_individually else "[yellow]combined[/yellow]"
            table.add_row(str(i), d.sub_id, mode, d.reason)

        self.console.print(table)
        self.console.print(
            "[dim](a) accept all  |  number toggles mode  |  Enter accepts[/dim]"
        )

        while True:
            try:
                choice = input("  choice> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                self.console.print("\n[dim]Review interrupted; keeping current decisions[/dim]")
                break

            if choice in ("", "a"):
                self.console.print("  [green]accepted[/green]")
                break

            try:
                idx = int(choice) - 1
                if 0 <= idx < len(decisions):
                    d = decisions[idx]
                    d.handle_individually = not d.handle_individually
                    new_mode = "individual" if d.handle_individually else "combined"
                    self.console.print(
                        f"  {d.sub_id} -> [bold]{new_mode}[/bold]"
                    )
                else:
                    self.console.print(f"  [red]Enter a number from 1 to {len(decisions)}[/red]")
            except ValueError:
                self.console.print("  [red]Invalid input[/red]")

        return decisions


    def review_all(
        self, generated_rules: list[GeneratedRule]
    ) -> list[ReviewedRule]:
        """Interactively review generated Prolog rules."""
        if not generated_rules:
            return []

        self.console.print(
            f"\n[bold cyan]Step 2: review generated rules "
            f"({len(generated_rules)})[/bold cyan]"
        )

        reviewed: list[ReviewedRule] = []

        for i, rule in enumerate(generated_rules, 1):
            self.console.print(
                f"\n[bold]({i}/{len(generated_rules)}) "
                f"{rule.technique_id} - target tactic: {rule.target_section.value}[/bold]"
            )

            if rule.validation_errors:
                self.console.print(
                    f"  [yellow]Validation warnings ({len(rule.validation_errors)}):[/yellow]"
                )
                for err in rule.validation_errors:
                    self.console.print(f"    - {err}")

            syntax = Syntax(
                rule.prolog_text, "prolog",
                theme="monokai", line_numbers=True,
            )
            self.console.print(Panel(syntax, title="Generated Prolog rule"))

            if rule.new_primitives:
                self.console.print(
                    f"   primitive: [cyan]{', '.join(rule.new_primitives)}[/cyan]"
                )
            if rule.new_derived:
                self.console.print(
                    f"   derived: [cyan]{', '.join(rule.new_derived)}[/cyan]"
                )
            if rule.new_tabled:
                self.console.print(
                    f"   tabled: [cyan]{', '.join(rule.new_tabled)}[/cyan]"
                )

            self.console.print(
                "[dim]  (a) Accept  (e) Edit  (s) Skip  (q) Quit[/dim]"
            )

            action = self._prompt_review_action()

            if action == "quit":
                self.console.print("[yellow]Review interrupted[/yellow]")
                break

            if action == "skip":
                self.console.print(f"  [dim]{rule.technique_id} [/dim]")
                continue

            if action == "edit":
                edited = self._edit_rule(rule)
                if edited is not None:
                    reviewed.append(edited)
                    self.console.print(
                        f"  [green]{rule.technique_id}   [/green]"
                    )
                else:
                    self.console.print(
                        f"  [dim]{rule.technique_id} edit canceled[/dim]"
                    )
                continue

            # accept
            reviewed.append(ReviewedRule(
                original=rule,
                action=ReviewAction.ACCEPT,
                final_prolog=rule.prolog_text,
                final_primitives=list(rule.new_primitives),
                final_derived=list(rule.new_derived),
                final_tabled=list(rule.new_tabled),
            ))
            self.console.print(
                f"  [green]{rule.technique_id} [/green]"
            )

        accepted = sum(1 for r in reviewed if r.action == ReviewAction.ACCEPT)
        edited = sum(1 for r in reviewed if r.action == ReviewAction.EDIT)
        self.console.print(
            f"\n[bold]Review summary: accepted {accepted}, edited {edited}, "
            f"total kept {len(reviewed)}[/bold]"
        )

        return reviewed

    def _prompt_review_action(self) -> str:
        """Prompt for accept, edit, skip, or quit."""
        while True:
            try:
                choice = input("  choice> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                return "quit"

            if choice in ("a", "accept", ""):
                return "accept"
            if choice in ("e", "edit"):
                return "edit"
            if choice in ("s", "skip"):
                return "skip"
            if choice in ("q", "quit"):
                return "quit"

            self.console.print("  [red]Choose a/e/s/q[/red]")

    def _edit_rule(self, rule: GeneratedRule) -> ReviewedRule | None:
        """Edit one generated rule in a temporary file."""
        tmp = Path(tempfile.mktemp(suffix=".P", prefix="satval_review_"))
        header = (
            f"% === {rule.technique_id} review draft ===\n"
            f"% Edit this file, then return to the terminal.\n"
            f"% Leave NEW_* markers if new declarations are needed.\n"
        )
        decl_lines = []
        for p in rule.new_primitives:
            decl_lines.append(f"% NEW_PRIMITIVE: {p}")
        for d in rule.new_derived:
            decl_lines.append(f"% NEW_DERIVED: {d}")
        for t in rule.new_tabled:
            decl_lines.append(f"% NEW_TABLED: {t}")

        content = header
        if decl_lines:
            content += "\n".join(decl_lines) + "\n\n"
        content += rule.prolog_text + "\n"

        tmp.write_text(content, encoding="utf-8")

        self.console.print(f"  [dim]Temporary edit file: {tmp}[/dim]")
        self.console.print(
            "[dim]Edit the file, then press Enter here. Type c to cancel.[/dim]"
        )

        try:
            resp = input("  continue> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            tmp.unlink(missing_ok=True)
            return None

        if resp == "c":
            tmp.unlink(missing_ok=True)
            return None

        if not tmp.exists():
            return None

        edited_text = tmp.read_text(encoding="utf-8").strip()
        tmp.unlink(missing_ok=True)

        if not edited_text:
            return None

        prolog_lines = []
        new_prims = []
        new_derivs = []
        new_tableds = []

        for line in edited_text.split("\n"):
            stripped = line.strip()
            if stripped.startswith("% NEW_PRIMITIVE:"):
                new_prims.append(stripped.split(":", 1)[1].strip())
            elif stripped.startswith("% NEW_DERIVED:"):
                new_derivs.append(stripped.split(":", 1)[1].strip())
            elif stripped.startswith("% NEW_TABLED:"):
                new_tableds.append(stripped.split(":", 1)[1].strip())
            elif stripped.startswith("% ==="):
                continue
            else:
                prolog_lines.append(line)

        final_prolog = "\n".join(prolog_lines).strip()
        if not final_prolog:
            return None

        return ReviewedRule(
            original=rule,
            action=ReviewAction.EDIT,
            final_prolog=final_prolog,
            final_primitives=new_prims,
            final_derived=new_derivs,
            final_tabled=new_tableds,
        )


    def apply_rules(
        self,
        reviewed: list[ReviewedRule],
        parsed: ParsedRulesFile,
    ) -> ApplyResult:
        """Insert reviewed rules into the configured rule file."""
        if not reviewed:
            return ApplyResult(
                backup_path="", inserted_count=0,
                new_primitives_added=[], new_derived_added=[],
                new_tabled_added=[],
            )

        if parsed.source_path and self.rules_path.resolve() != parsed.source_path:
            raise ValueError("Apply target differs from the source used in review.")
        if self.rules_path.read_text(encoding="utf-8") != parsed.raw_text:
            raise ValueError("Rules changed since review; reload before applying.")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        backup_path = self.rules_path.with_name(
            f"{self.rules_path.stem}_backup_{timestamp}{self.rules_path.suffix}"
        )

        lines = parsed.raw_text.split("\n")
        tags = [source_rule_id(lines, rule.line_start) for rule in parsed.rules]
        last_tag = max((int(tag.split("-")[1]) for tag in tags if tag), default=0)

        primitives, derived = declared_signatures(parsed)
        tabled = {f"{name}/{arity}" for name, arity in parsed.tabled}

        from .dedup import extract_rule_blocks, rule_signature

        existing_sigs: set[str] = set()
        for rule in parsed.rules:
            existing_sigs.add(rule_signature(rule.raw_text))

        section_rules: dict[Tactic, list[str]] = {}
        new_sigs: set[str] = set()
        actual_inserted = 0
        surviving_reviewed_indices: set[int] = set()

        for idx, r in enumerate(reviewed):
            tactic = r.original.target_section
            blocks = extract_rule_blocks(r.final_prolog)
            for block_text, sig in blocks:
                if sig is None:
                    continue
                if sig in existing_sigs or sig in new_sigs:
                    continue
                new_sigs.add(sig)
                if last_tag:
                    # Give the new clause its own corpus ID; adjacent clause tags
                    # must stay attached to their original source.
                    block_rules = RulesParser().parse_text(block_text).rules
                    if len(block_rules) != 1:
                        raise ValueError("Reviewed block does not contain one valid rule.")
                    last_tag += 1
                    tech_id = block_rules[0].sparta_id or r.original.technique_id
                    block_text = f"% V2-{last_tag:04d} {tech_id} updater\n{block_text}"
                section_rules.setdefault(tactic, []).append(block_text)
                actual_inserted += 1
                surviving_reviewed_indices.add(idx)

        all_new_prims: list[str] = []
        all_new_derived: list[str] = []
        all_new_tabled: list[str] = []
        formatted = {"primitive": [], "derived": [], "tabled": []}

        for idx, r in enumerate(reviewed):
            if idx not in surviving_reviewed_indices:
                continue
            for kind, additions, known, pending in (
                ("primitive", r.final_primitives, primitives, all_new_prims),
                ("derived", r.final_derived, derived, all_new_derived),
                ("tabled", r.final_tabled, tabled, all_new_tabled),
            ):
                for decl in additions:
                    signature, line = _reviewed_declaration(decl, kind)
                    if signature not in known:
                        known.add(signature)
                        pending.append(decl)
                        formatted[kind].append(line)

        if actual_inserted and parsed.is_v2:
            # Validate the approved clauses against the declarations that will
            # actually be written, including declarations from other kept drafts.
            inserted = "\n".join(block for blocks in section_rules.values() for block in blocks)
            errors = predicate_errors(inserted, primitives, derived, tabled)
            if errors:
                raise ValueError("Invalid reviewed v2 rules:\n" + "\n".join(errors))

        insertions: list[tuple[int, str]] = []

        if all_new_prims:
            last_prim_line = self._find_last_declaration_line(lines, "primitive")
            prim_text = "\n".join(formatted["primitive"])
            insertions.append((last_prim_line, prim_text))

        if all_new_derived:
            last_derived_line = self._find_last_declaration_line(lines, "derived")
            derived_text = "\n".join(formatted["derived"])
            insertions.append((last_derived_line, derived_text))

        if all_new_tabled:
            last_tabled_line = self._find_last_tabled_line(lines)
            if last_tabled_line < 0:
                last_tabled_line = self._find_last_declaration_line(lines, "derived") + 1
            tabled_text = "\n".join(formatted["tabled"])
            insertions.append((last_tabled_line, tabled_text))

        for tactic, prolog_texts in section_rules.items():
            insert_line = self._find_section_insert_point(parsed, tactic)
            combined = "\n\n".join(prolog_texts)
            insertions.append((insert_line, "\n" + combined + "\n"))

        insertions.sort(key=lambda x: x[0], reverse=True)
        for line_idx, text in insertions:
            new_lines = text.split("\n")
            for j, nl in enumerate(new_lines):
                lines.insert(line_idx + 1 + j, nl)

        shutil.copy2(self.rules_path, backup_path)
        if actual_inserted:
            final_text = "\n".join(lines)
            with tempfile.NamedTemporaryFile(dir=self.rules_path.parent, delete=False) as handle:
                temporary = Path(handle.name)
            try:
                temporary.write_text(final_text, encoding="utf-8")
                temporary.replace(self.rules_path)
            finally:
                temporary.unlink(missing_ok=True)

        return ApplyResult(
            backup_path=str(backup_path),
            inserted_count=actual_inserted,
            new_primitives_added=all_new_prims,
            new_derived_added=all_new_derived,
            new_tabled_added=all_new_tabled,
        )


    def _find_last_declaration_line(
        self, lines: list[str], kind: str
    ) -> int:
        """Return the last declaration line for a declaration kind."""
        pattern = re.compile(rf"^\s*{kind}\(")
        last = -1
        for i, line in enumerate(lines):
            if pattern.match(line):
                last = i
        return last

    def _find_last_tabled_line(self, lines: list[str]) -> int:
        """Return the last table declaration line."""
        last = -1
        for i, line in enumerate(lines):
            if _TABLED_DECL_RE.match(line.strip()):
                last = i
        return last

    def _find_section_insert_point(
        self, parsed: ParsedRulesFile, tactic: Tactic
    ) -> int:
        """Return the insertion point for a tactic section."""
        target_sec = None
        for sec in parsed.sections:
            if sec.tactic == tactic:
                target_sec = sec
                break

        if target_sec and target_sec.last_rule_line > 0:
            return target_sec.last_rule_line - 1  # 1-based to 0-based

        if parsed.sections:
            last_sec = parsed.sections[-1]
            if last_sec.last_rule_line > 0:
                return last_sec.last_rule_line - 1
        return len(parsed.raw_text.split("\n")) - 1




def _reviewed_declaration(decl: str, kind: str) -> tuple[str, str]:
    """Return the signature and the exact Prolog declaration to insert."""
    term = decl.strip().removesuffix(".").strip()
    if kind == "tabled":
        term = re.sub(r"^:-\s*table\s+", "", term)
    elif term.startswith(kind + "(") and term.endswith(")"):
        term = term[len(kind) + 1:-1].strip()
    indicator = re.fullmatch(r"([a-z]\w*)/(0|[1-9]\d*)", term)
    if indicator:
        if kind == "tabled":
            return term, f":- table {term}."
        name, arity = indicator.groups()
        args = ", ".join(f"_a{i + 1}" for i in range(int(arity)))
        return term, f"{kind}({name}({args}))."
    if kind != "tabled" and re.fullmatch(r"[a-z]\w*\(\s*(?:\w+\s*(?:,\s*\w+\s*)*)?\)", term):
        return atom_signature(term), f"{kind}({term})."
    raise ValueError(f"Invalid {kind} declaration: {decl}")
