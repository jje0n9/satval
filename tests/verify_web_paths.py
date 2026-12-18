"""Audit saved web proofs against actual ground rule joins and XSB.

python -m tests.verify_web_paths RUN_DIRECTORY OUTPUT_DIRECTORY
The input run is read-only; the report and isolated XSB fixture go to OUTPUT.
"""
from collections import defaultdict
from pathlib import Path
import json
import re
import subprocess
import sys

from risk_assessment.io import load_arcs, load_vertices
from satval_project.prolog import parse_document
from satval_rules.inspect import parse
from satval_rules.verify import xsb_program
from satval_rules.witness import terms, fresh, unify, subst


def matches(clause, head, required):
    patterns=fresh(terms(clause.head)+terms(clause.body),'audit')
    env={}
    if not unify(patterns[0], terms(head)[0], env): return False
    facts=[terms(label)[0] for label in required]
    def join(rest, bindings, used):
        if not rest: return len(used)==len(facts)
        pattern=rest[0]
        if pattern.name=='satvalDistinct':
            bound=subst(pattern, bindings)
            return bound.args[0]!=bound.args[1] and join(rest[1:],bindings,used)
        for i, fact in enumerate(facts):
            trial=bindings.copy()
            if unify(pattern,fact,trial) and join(rest[1:],trial,used|{i}): return True
        return False
    return join(patterns[1:],env,set())


def audit(folder, out):
    out.mkdir(parents=True, exist_ok=True)
    rules=(folder/'input_rules.P').read_text(encoding='utf-8')
    _,clauses=parse(rules)
    by_label=defaultdict(list)
    for clause in clauses: by_label[clause.description].append(clause)
    vertices=folder/'goal_1/VERTICES.CSV'
    nodes=load_vertices(str(vertices)); children,parents=load_arcs(str(folder/'goal_1/ARCS.CSV'))
    paths=json.loads((folder/'goal_1/paths.json').read_text())['paths']
    reports=[]; all_queries=set()
    for path in paths:
        members=set(path['proof_node_ids']); errors=[]; rule_joins=0
        edges={(e['from'],e['to']) for e in path['proof_edges']}
        expected={(p,c) for p in members for c in children.get(p,[]) if c in members}
        if edges!=expected: errors.append('serialized_edges_mismatch')
        seen=set(); visiting=set()
        def walk(n):
            if n in visiting: errors.append(f'cycle:{n}'); return
            if n in seen:return
            seen.add(n);visiting.add(n)
            for c in children.get(n,[]):
                if c in members:walk(c)
            visiting.remove(n)
        walk(1)
        if seen!=members:errors.append('disconnected_nodes')
        for n in sorted(members):
            cs=set(children.get(n,[]))&members
            if nodes[n].ntype=='OR' and len(cs)!=1:errors.append(f'multiple_or_choices:{n}:{sorted(cs)}')
            if nodes[n].ntype!='AND':
                all_queries.add(nodes[n].label)
                continue
            if cs!=set(children.get(n,[])): errors.append(f'missing_prerequisite:{n}')
            description=re.fullmatch(r'RULE \d+ \((.*)\)',nodes[n].label)[1]
            for parent in set(parents.get(n,[]))&members:
                required=[nodes[c].label for c in cs]
                if not any(matches(clause,nodes[parent].label,required) for clause in by_label[description]):
                    errors.append(f'ground_join_mismatch:{n}:{parent}')
                rule_joins+=1
        reports.append(dict(rank=path['rank'],id=path['path_id'],nodes=len(members),
            rules_checked=rule_joins,errors=errors,
            rf_facts=[nodes[n].label for n in sorted(members) if nodes[n].label.startswith('linkCapable(')],
            goal_rules=[nodes[n].label for n in children[1] if n in members]))
    # Independent XSB queries use only the saved executable input, including
    # preprocessor output; no graph conclusions are seeded as input facts.
    facts=[s.fact.render() for s in parse_document((folder/'goal_1/input.P').read_text(encoding='utf-8'))
           if s.fact and s.fact.predicate!='attackGoal']
    case=dict(id='saved_path_facts',facts=facts,yes=sorted(all_queries),no=[])
    (out/'audit.P').write_text(xsb_program(rules,case),encoding='utf-8',newline='\n')
    (out/'audit.xsb').write_text("['/tmp/audit.P'],run.\n",encoding='ascii',newline='\n')
    command=['docker','run','--rm','--network','none','--mount',f'type=bind,source={out.resolve()},target=/audit,readonly',
        'wilbercui/mulval','bash','-lc','cp /audit/audit.P /tmp/audit.P; /root/XSB/bin/xsb --quietload < /audit/audit.xsb']
    result=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
    log=result.stdout+'\n'+result.stderr
    (out/'xsb.log').write_text(log,encoding='utf-8')
    passed=set(re.findall(r'PASS:saved_path_facts:(\d+)',log))
    xsb_ok=result.returncode==0 and len(passed)==len(all_queries) and not re.search(r'FAIL:|\+\+Error|Abort|Undefined predicate',log)
    report=dict(run_id=folder.name,paths=reports,ground_queries=len(all_queries),xsb_passed=len(passed),
                xsb_ok=xsb_ok,passed=xsb_ok and not any(p['errors'] for p in reports))
    (out/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False),flush=True)
    return report


if __name__=='__main__':
    audit(Path(sys.argv[1]),Path(sys.argv[2]))
