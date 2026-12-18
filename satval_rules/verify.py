"""Run: python -m satval_rules.verify --xsb --out-dir examples/output/rule_verification."""
from __future__ import annotations
import argparse,json,re,shutil,subprocess
from collections import Counter
from pathlib import Path
from .inspect import inspect,index_document,parse,meta_definitions
from .regressions import scenarios
ROOT=Path(__file__).resolve().parents[1]

def xsb_program(text: str, case: dict) -> str:
    parsed,clauses=parse(text)
    signatures={(p.name,p.arity) for p in parsed.primitives+parsed.derived}
    # Absence is false, not an undefined-procedure error. No positive facts added.
    lines=[f':- table {n}/{a}.' for n,a in sorted(signatures)]
    lines += [f"{n}({','.join('_' for _ in range(a))}) :- fail." for n,a in sorted(signatures)]
    lines += [c.text for c in clauses]
    lines += meta_definitions(text)
    lines += [line.strip() for line in text.splitlines() if re.match(r'^[a-z]\w*\([^()]*\)\.$',line.strip()) and not line.startswith(('primitive(','derived('))]
    lines += [f+'.' for f in case['facts']]
    checks=[]
    for expected,key in [(True,'yes'),(False,'no')]:
        for q in case[key]:
            i=len(checks);yes,no=('PASS','FAIL') if expected else ('FAIL','PASS')
            checks.append(f"(({q}) -> writeln('{yes}:{case['id']}:{i}') ; writeln('{no}:{case['id']}:{i}'))")
    lines += ['run :- '+',\n'.join(checks)+', halt.']
    return '\n'.join(lines)+'\n'

def run_xsb(text: str, output: Path, image='wilbercui/mulval', with_examples=False) -> dict:
    cases=scenarios(ROOT)
    if with_examples:
        from .example_checks import example_scenarios
        cases.extend(example_scenarios(ROOT,output))
    fixtures=output/'fixtures';fixtures.mkdir(parents=True,exist_ok=True)
    for case in cases:
        (fixtures/(case['id']+'.P')).write_text(xsb_program(text,case),encoding='utf-8')
        (fixtures/(case['id']+'.xsb')).write_text(f"['/tmp/{case['id']}.P'],run.\n",encoding='ascii')
    # A manifest prevents obsolete fixtures from earlier runs being executed.
    (output/'cases.txt').write_text('\n'.join(c['id'] for c in cases)+'\n',encoding='ascii',newline='\n')
    shell='cp /audit/fixtures/*.P /tmp/; while read name; do /root/XSB/bin/xsb --quietload < "/audit/fixtures/$name.xsb"; done < /audit/cases.txt'
    command=['docker','run','--rm','--network','none','--mount',f'type=bind,source={output.resolve()},target=/audit,readonly',image,'bash','-lc',shell]
    result=subprocess.run(command,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
    log=result.stdout+'\n'+result.stderr
    (output/'xsb.log').write_text(log,encoding='utf-8')
    passes=re.findall(r'\bPASS:([a-z_0-9]+):(\d+)',log);failures=re.findall(r'\bFAIL:([^\r\n]+)',log)
    expected={(c['id'],str(i)) for c in cases for i in range(len(c['yes'])+len(c['no']))}
    report={'case_count':len(cases),'assertions':len(expected),'passed_assertions':len(passes),
            'failed_assertions':failures,'missing_assertions':sorted(expected-set(passes)),
            'returncode':result.returncode,'errors':bool(re.search(r'\+\+Error|Abort|Undefined predicate',log,re.I)),
            'case_kinds':dict(Counter(c['kind'] for c in cases)),'cases':cases}
    report['passed']=result.returncode==0 and not failures and not report['missing_assertions'] and not report['errors'] and len(passes)==len(expected)
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--xsb',action='store_true');ap.add_argument('--examples',action='store_true',help='Also generate real physical evidence and test both examples plus missing-condition variants');ap.add_argument('--out-dir',type=Path,default=ROOT/'examples/output/rule_verification');args=ap.parse_args()
    if args.examples and not args.xsb:ap.error('--examples requires --xsb')
    out=args.out_dir.resolve();out.mkdir(parents=True,exist_ok=True)
    text=(ROOT/'SatVAL_rules.P').read_text(encoding='utf-8');dependencies=inspect(text)
    structural_ok=not any(dependencies[k] for k in ('undeclared_signatures','unproduced_dependencies','unbound_head_variables','structurally_unreachable_heads'))
    bundled=json.loads((ROOT/'satval_input_generator/rule_index_SatVAL_rules.json').read_text(encoding='utf-8'))
    index_equal=bundled==index_document(text)
    import hashlib
    report={'rules_sha256':hashlib.sha256(text.encode()).hexdigest(),
            'structural_checks_passed':structural_ok,'index_matches_rules':index_equal,'dependencies':dependencies}
    if args.xsb:report['xsb']=run_xsb(text,out,with_examples=args.examples)
    report['passed']=structural_ok and index_equal and (not args.xsb or report['xsb']['passed'])
    (out/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('dependencies','xsb')},indent=2))
    if args.xsb:print(json.dumps({k:v for k,v in report['xsb'].items() if k!='cases'},indent=2))
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
