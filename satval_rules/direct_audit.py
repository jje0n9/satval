"""Cross-check every synthesized witness on the unprefixed production clauses."""
from pathlib import Path
import json,re,subprocess,hashlib,argparse
from .verify import xsb_program
from .repair_cases import repair_cases

ROOT=Path(__file__).resolve().parents[1]

def run(manifest_path,out):
    text=(ROOT/'SatVAL_rules.P').read_text(encoding='utf-8')
    manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest['rules_sha256']!=hashlib.sha256(text.encode()).hexdigest():raise ValueError('Stale manifest')
    cases=[]
    for record in manifest['rules']:
        w=record['witness']
        if w['status']=='witness':cases.append(dict(id=f'original_rule_{record["id"]}',kind='original_clause_witness',facts=w['facts'],yes=[w['roots'][0],'('+', '.join(w['body'])+')'],no=[]))
    cases+=repair_cases();out.mkdir(parents=True,exist_ok=True)
    fixtures=out/'fixtures';fixtures.mkdir(exist_ok=True)
    for c in cases:
        (fixtures/(c['id']+'.P')).write_text(xsb_program(text,c),encoding='utf-8',newline='\n')
        (fixtures/(c['id']+'.xsb')).write_text(f"['/tmp/{c['id']}.P'],run.\n",encoding='ascii')
    (out/'cases.txt').write_text('\n'.join(c['id'] for c in cases)+'\n',encoding='ascii',newline='\n')
    shell='while read n; do cp "/audit/fixtures/$n.P" /tmp/; /root/XSB/bin/xsb --quietload < "/audit/fixtures/$n.xsb"; done < /audit/cases.txt'
    with (out/'xsb.log').open('w',encoding='utf-8') as stream:
        p=subprocess.run(['docker','run','--rm','--network','none','--mount',f'type=bind,source={out.resolve()},target=/audit,readonly',
                          'wilbercui/mulval','bash','-lc',shell],stdout=stream,stderr=subprocess.STDOUT,timeout=900)
    log=(out/'xsb.log').read_text(encoding='utf-8')
    expected={(c['id'],str(i)) for c in cases for i in range(len(c['yes'])+len(c['no']))}
    passed=set(re.findall(r'PASS:(\w+):(\d+)',log))
    result=dict(rules_sha256=manifest['rules_sha256'],cases=cases,assertions=len(expected),passed=len(passed),
                missing=sorted(expected-passed),failures=re.findall(r'FAIL:([^\r\n]+)',log),
                errors=re.findall(r'^.*(?:\+\+Error|Undefined predicate|Abort).*$',log,re.M|re.I),returncode=p.returncode)
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='cases'},indent=2))
    return int(bool(result['missing'] or result['failures'] or result['errors'] or p.returncode))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,default=ROOT/'examples/output/rule_exhaustive/manifest.json')
    parser.add_argument('--out-dir',type=Path,default=ROOT/'examples/output/rule_exhaustive_direct')
    args=parser.parse_args();raise SystemExit(run(args.manifest,args.out_dir))
