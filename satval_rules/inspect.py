"""Inspect the actual Horn clauses, rather than trusting a stale dependency index."""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import re
from pathlib import Path
from sparta_updater.parser import RulesParser
from sparta_updater.interaction import interactions

CALL = re.compile(r'\b([a-z][A-Za-z0-9_]*)\(([^()]*)\)')
VARIABLE = re.compile(r'(?<![A-Za-z0-9_])[A-Z][A-Za-z0-9_]*')
LINKS = {'linkCapable','linkPrecedes','temporalCrosslinkStep','gsUplinkOverlapOpportunity','orbitalContact'}

def meta_signatures(text: str) -> set[str]:
    return {sig for term in re.findall(r'^meta\((.*)\)\.',text,re.M) for sig in signatures(term)}

def meta_definitions(text: str) -> list[str]:
    names={sig.split('/')[0] for sig in meta_signatures(text)}
    return [line for line in text.splitlines() if line.split('(',1)[0] in names and ' :- ' in line and line.endswith('.')]

@dataclass(frozen=True)
class Clause:
    head: str
    body: str
    line: int
    technique: str | None
    description: str

    @property
    def text(self): return self.head+' :- '+self.body+'.'
    @property
    def signature(self): return signatures(self.head)[0]
    @property
    def dependencies(self): return list(dict.fromkeys(signatures(self.body)))

def signatures(text: str) -> list[str]:
    return [f'{m[1]}/{len(m[2].split(","))}' for m in CALL.finditer(text)]

def parse(text: str):
    parsed=RulesParser().parse_text(text)
    clauses=[]
    for rule in parsed.rules:
        block = next(interactions(rule.raw_text))
        clauses.append(Clause(block.head,block.body,rule.line_start,rule.sparta_id,rule.rule_desc_text))
    return parsed,clauses

def index_document(text: str) -> dict:
    parsed,clauses=parse(text)
    meta=meta_signatures(text)
    return {'metadata':{'purpose':'Dependency index generated from actual SatVAL rules',
            'source_file':'SatVAL_rules.P','source_sha256':hashlib.sha256(text.encode()).hexdigest(),
            'rule_count':len(clauses),'primitive_declaration_count':len(parsed.primitives),
            'derived_declaration_count':len(parsed.derived),'link_demand_predicates':sorted(LINKS)},
            'rules':[{'id':f'rule_{i:04d}','head':c.signature,'body':[p for p in c.dependencies if p not in meta],
                      'link_demands':[p.split('/')[0] for p in c.dependencies if p.split('/')[0] in LINKS],
                      'source_line':c.line,'technique':c.technique}
                     for i,c in enumerate(clauses,1)]}

def inspect(text: str) -> dict:
    parsed,clauses=parse(text)
    primitive={f'{p.name}/{p.arity}' for p in parsed.primitives}
    derived={f'{p.name}/{p.arity}' for p in parsed.derived}
    meta=meta_signatures(text)
    produced={c.signature for c in clauses if c.body!='fail'}
    used={p for c in clauses for p in c.dependencies}
    unbound=[]
    for c in clauses:
        if c.body=='fail':continue
        variables=lambda t:set(VARIABLE.findall(re.sub(r"'(?:[^'\\]|\\.)*'",'',t)))
        missing=variables(c.head)-variables(c.body)
        if missing: unbound.append({'line':c.line,'variables':sorted(missing),'head':c.head})
    reachable=set(primitive|meta)
    while True:
        before=len(reachable)
        reachable.update(c.signature for c in clauses if c.body!='fail' and set(c.dependencies)<=reachable)
        if len(reachable)==before: break
    duplicate=defaultdict(list)
    for c in clauses: duplicate[re.sub(r'\s+','',c.text)].append(c.line)
    return {'rules':len(clauses),'technique_ids':len({c.technique for c in clauses if c.technique}),
            'primitive_signatures':sorted(primitive),'derived_signatures':sorted(derived),
            'meta_signatures':sorted(meta),
            'undeclared_signatures':sorted((used|produced)-(primitive|derived|meta)),
            'unproduced_dependencies':sorted(used-(primitive|produced|meta)),
            'unbound_head_variables':unbound,
            'structurally_unreachable_heads':sorted(produced-reachable),
            'unused_derived_declarations':sorted(derived-(used|produced)),
            'duplicate_clauses':[v for v in duplicate.values() if len(v)>1],
            'edges':[{'head':c.signature,'body':c.dependencies,'line':c.line,'technique':c.technique} for c in clauses],
            'scope':'Signature/declaration/producer/variable checks. Structural reachability does not prove argument-level joins or semantics; use XSB regression cases.'}

def validate_static_scope(text: str) -> None:
    # Use the actual parser so comments/strings cannot add fake attacker declarations.
    from satval_project.prolog import parse_document
    from .contracts import onboard_scope_errors
    statements = parse_document(text)
    scope_errors = onboard_scope_errors(statements)
    if scope_errors:
        raise ValueError(scope_errors[0][2])
    actors={s.fact.arguments[0] for s in statements if s.fact and s.fact.predicate=='attacker' and len(s.fact.arguments)==1}
    if len(actors)>1:
        raise ValueError('SatVAL legacy execCode/netAccess facts support one attacker per analysis; split multiple attackers into separate scenarios.')
    for s in statements:
        if s.fact and s.fact.predicate=='initialExecution' and s.fact.arguments[0] not in actors:
            raise ValueError('initialExecution must belong to the declared attacker.')

def contract_gaps(static_text: str, rules_text: str) -> dict:
    from satval_project.prolog import parse_document
    _,clauses=parse(rules_text)
    marker='% Reviewed semantic contracts (2026-11-05).'
    new_section=rules_text.split(marker,1)[1] if marker in rules_text else ''
    contracts=set(re.findall(r'^primitive\((\w+)\(',new_section,re.M))
    statements=parse_document(static_text)
    present={s.fact.predicate for s in statements if s.fact}
    goals=[]
    for s in statements:
        if s.fact and s.fact.predicate=='attackGoal':goals.extend(signatures(s.fact.arguments[0]))
    demanded=set(goals)
    while True:
        before=len(demanded)
        demanded.update(p for c in clauses if c.signature in demanded for p in c.dependencies)
        if before==len(demanded):break
    missing=sorted({sig.split('/')[0] for sig in demanded if sig.split('/')[0] in contracts}-present)
    return {'missing_contract_types_on_possible_goal_branches':missing,
            'provided_contract_types':sorted(contracts&present),
            'note':'Branch-level input inventory, not proof that every listed contract is required. OR alternatives may succeed without it. Missing inputs are not evidence of safety.',
            'attacker_scope':'single_actor','rules_sha256':hashlib.sha256(rules_text.encode()).hexdigest()}
