"""Per-clause, premise-deletion and argument-sensitive producer/consumer audit.

Run python -m satval_rules.exhaustive --xsb. No production rules are modified.
Synthetic primitive witnesses are NOT assertions about an actual spacecraft.
"""
from __future__ import annotations
import argparse,hashlib,json,re,subprocess,time
from collections import Counter,defaultdict
from pathlib import Path
from .witness import WitnessModel,Term,terms,fresh,subst,unify,variable,deref

ROOT=Path(__file__).resolve().parents[1]

def write_json(path,data):path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def ground(ts):
    env={};count=0
    for t in ts:
        for x in t.args:
            if variable(x) and x not in env:count+=1;env[x]='g'+str(count)
    return [subst(t,env) for t in ts]

def scoped(t,context,prefix='sv'):
    if t.name=='satvalDistinct':return f'({t.args[0]} \\= {t.args[1]})'
    return f'{prefix}_{t.name}('+', '.join([context,*t.args])+')'

def call_body(body,context,prefix='sv'):return ', '.join(scoped(t,context,prefix) for t in body) or 'true'

def engine(m):
    signatures=m.primitives|{h.sig for h,b in m.rules}
    lines=[]
    for sig in sorted(signatures):
        name,arity=sig.split('/');arity=int(arity)
        lines += [f':- table sv_{name}/{arity+1}.',f"sv_{name}({','.join('_' for _ in range(arity+1))}) :- fail.",
                  f"lc_{name}({','.join('_' for _ in range(arity+1))}) :- fail."]
    for rid,(h,b) in enumerate(m.rules,1):
        lines.append(scoped(h,'Ctx')+' :- '+call_body(b,'Ctx')+'.')
        lines.append(f'hit_{rid}(Ctx,{h.render()}) :- '+call_body(b,'Ctx')+'.')
        lines.append(f'local_{rid}(Ctx,{h.render()}) :- '+call_body(b,'Ctx','lc')+'.')
    for ts in m.fixed.values():
        for t in ts:lines.append(scoped(t,'_Ctx')+'.')
    return '\n'.join(lines)+'\n'

def build(m,out):
    records=[];edges=[];cases=[]
    def case(cid,kind,facts,queries,expected=None,extra=None,**meta):
        cases.append(dict(id=cid,kind=kind,facts=facts,queries=queries,expected=expected or {},extra=extra or [],**meta))
    for rid,(h,b) in enumerate(m.rules,1):
        src=m.source[rid-1]
        w=m.rule_witness(rid,budget=40000,max_depth=24)
        record=dict(id=rid,line=src.line,technique=src.technique,head=src.head,body=src.body,
                    description=src.description,witness=w,local_cases=[],full_cases=[])
        # Isolated tests keep distinct variables distinct, to expose accidental
        # existential reuse or missing role/target joins in the authored clause.
        gh,*gb=ground([h,*b]);localfacts=[t.render() for t in gb if t.name!='satvalDistinct']
        cid=f'r{rid}_local_positive'
        case(cid,'local_positive',localfacts,{'hit':f'local_{rid}(CASE,{gh.render()})'},{'hit':True},prefix='lc',rule=rid)
        record['local_cases'].append(cid)
        for j,t in enumerate(gb):
            cid=f'r{rid}_local_remove_{j}'
            if t.name=='satvalDistinct':
                # Falsify comparison consistently; it is not an input fact.
                old,new=t.args
                replace=lambda term:Term(term.name,tuple(new if x==old else x for x in term.args))
                fs=[replace(t2).render() for t2 in gb if t2.name!='satvalDistinct'];query=replace(gh)
            else:fs=[f for f in localfacts if f!=t.render()];query=gh
            case(cid,'local_premise_removal',fs,{'hit':f'local_{rid}(CASE,{query.render()})'},prefix='lc',rule=rid,premise=j,removed=t.render())
            record['local_cases'].append(cid)
        if w['status']=='witness':
            target=w['roots'][0];cid=f'r{rid}_full_positive'
            case(cid,'full_positive',w['facts'],{'hit':f'hit_{rid}(CASE,{target})','head':scoped(terms(target)[0],'CASE')},{'hit':True,'head':True},rule=rid)
            record['full_cases'].append(cid)
            for j,support in enumerate(w['supports']):
                if not support:continue
                cid=f'r{rid}_full_remove_{j}';premise=terms(w['body'][j])[0]
                case(cid,'full_support_removal',[f for f in w['facts'] if f not in support],
                    {'hit':f'hit_{rid}(CASE,{target})','head':scoped(terms(target)[0],'CASE'),'premise':scoped(premise,'CASE')},
                    rule=rid,premise=j,removed=support)
                record['full_cases'].append(cid)
        records.append(record)
    # Every producer clause against every individual consumer occurrence.
    for consumer,(ch,cb) in enumerate(m.rules,1):
        for position,term in enumerate(cb):
            for producer in m.by_head.get(term.sig,[]):
                eid=len(edges)+1
                pp=fresh([m.rules[producer-1][0],*m.rules[producer-1][1]],f'e{eid}p')
                cc=fresh([ch,*cb],f'e{eid}c');env={}
                row=dict(id=eid,producer=producer,consumer=consumer,premise=position,signature=term.sig)
                if not unify(pp[0],cc[position+1],env):
                    row['status']='incompatible_constants';edges.append(row);continue
                joined=[subst(t,env) for t in pp+cc];grounded=ground(joined)
                gp=grounded[:len(pp)];gc=grounded[len(pp):]
                row.update(status='unifiable',producer_output=gp[0].render(),consumer_input=gc[position+1].render(),cases=[])
                # The middle predicate is produced ONLY by this producer clause.
                # Other consumer premises cannot seed the tested middle relation.
                producer_def=f'edge_mid(CASE,{pp[0].render()}) :- '+call_body(pp[1:],'CASE','lc')+'.'
                consumer_body=[f'edge_mid(CASE,{t.render()})' if j==position else scoped(t,'CASE','lc') for j,t in enumerate(cc[1:])]
                consumer_def=f'edge_end(CASE,{cc[0].render()}) :- '+', '.join(consumer_body)+'.'
                facts=[t.render() for t in gp[1:]+gc[1:position+1]+gc[position+2:] if t.name!='satvalDistinct']
                cid=f'e{eid}_positive'
                case(cid,'edge_positive',facts,{'producer':f'edge_mid(CASE,{gp[0].render()})','consumer':f'edge_end(CASE,{gc[0].render()})'},
                     {'producer':True,'consumer':True},extra=[producer_def,consumer_def],prefix='lc',edge=eid)
                row['cases'].append(cid)
                # Receiver-side mismatch probes change each output argument in
                # turn. An ignored argument is reported, never assumed an error.
                for arg in range(len(gp[0].args)):
                    mutated=Term(gp[0].name,tuple('wrong_binding' if j==arg else x for j,x in enumerate(gp[0].args)))
                    cid=f'e{eid}_mismatch_{arg}'
                    fs=[t.render() for t in gc[1:position+1]+gc[position+2:] if t.name!='satvalDistinct']
                    case(cid,'edge_argument_mismatch',fs,{'consumer':f'edge_end(CASE,{gc[0].render()})'},
                         extra=[f'edge_mid(CASE,{mutated.render()}).',consumer_def],prefix='lc',edge=eid,argument=arg)
                    row['cases'].append(cid)
                # Primitive-rooted path through this exact pair, not just names.
                w=m.edge(producer,consumer,position,budget=10000,max_depth=20)
                row['witness']=w
                if w['status']=='witness':
                    cid=f'e{eid}_full';ph,dh,_=w['roots']
                    case(cid,'edge_full_positive',w['facts'],{'producer':f'hit_{producer}(CASE,{ph})','consumer':f'hit_{consumer}(CASE,{dh})'},
                         {'producer':True,'consumer':True},edge=eid)
                    row['cases'].append(cid)
                edges.append(row)
        if consumer%50==0:print(f'Built rules/joins through consumer {consumer}; {len(edges)} candidates',flush=True)
    manifest=dict(rules=records,edges=edges,cases=cases)
    write_json(out/'manifest.json',manifest)
    return manifest

def run_xsb(m,data,out,batch_size=180):
    base=engine(m);cases=data['cases'];batches=out/'batches';batches.mkdir(exist_ok=True)
    commands=[]
    for batch,start in enumerate(range(0,len(cases),batch_size)):
        lines=[base];checks=[]
        for c in cases[start:start+batch_size]:
            context=c['id'];prefix=c.get('prefix','sv')
            for f in dict.fromkeys(c['facts']):lines.append(scoped(terms(f)[0],context,prefix)+'.')
            lines.extend(line.replace('CASE',context) for line in c['extra'])
            for key,query in c['queries'].items():
                q=query.replace('CASE',context)
                checks.append(f"(({q}) -> writeln('RESULT:{context}:{key}:true') ; writeln('RESULT:{context}:{key}:false'))")
        # A single giant conjunction exceeds XSB 3.6's compiler local-variable
        # limit after specialization. Separate failure-driven checks keep each
        # compiled clause bounded and execute every assertion exactly once.
        lines.extend('check :- '+check+', fail.' for check in checks)
        lines += ['check.','run :- check, halt.']
        name=f'batch_{batch:04d}'
        (batches/(name+'.P')).write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
        (batches/(name+'.xsb')).write_text(f"['/tmp/{name}.P'],run.\n",encoding='ascii')
        commands.append(name)
    (out/'batches.txt').write_text('\n'.join(commands)+'\n',encoding='ascii',newline='\n')
    shell='while read n; do cp "/audit/batches/$n.P" /tmp/; /root/XSB/bin/xsb --quietload < "/audit/batches/$n.xsb"; done < /audit/batches.txt'
    log=out/'xsb.log';print(f'Running {len(cases)} cases in {len(commands)} XSB batches',flush=True)
    with log.open('w',encoding='utf-8') as stream:
        result=subprocess.run(['docker','run','--rm','--network','none','--mount',f'type=bind,source={out.resolve()},target=/audit,readonly',
                               'wilbercui/mulval','bash','-lc',shell],stdout=stream,stderr=subprocess.STDOUT,timeout=900)
    text=log.read_text(encoding='utf-8');observed=defaultdict(dict)
    for cid,key,value in re.findall(r'RESULT:(\w+):(\w+):(true|false)',text):observed[cid][key]=value=='true'
    failures=[];missing=[]
    for c in cases:
        c['results']=observed[c['id']]
        for key in c['queries']:
            if key not in c['results']:missing.append([c['id'],key])
        for key,value in c['expected'].items():
            if c['results'].get(key)!=value:failures.append([c['id'],key,value,c['results'].get(key)])
    return dict(returncode=result.returncode,result_count=sum(map(len,observed.values())),
                failures=failures,missing=missing,errors=re.findall(r'^.*(?:\+\+Error|Undefined predicate|Abort).*$' ,text,re.M|re.I))

def summarize(data,run):
    cases=data['cases'];byid={c['id']:c for c in cases}
    return dict(rule_count=len(data['rules']),rule_witness_status=dict(Counter(r['witness']['status'] for r in data['rules'])),
        edge_count=len(data['edges']),edge_status=dict(Counter(e['status'] for e in data['edges'])),
        edge_witness_status=dict(Counter(e['witness']['status'] for e in data['edges'] if 'witness' in e)),
        case_count=len(cases),case_kinds=dict(Counter(c['kind'] for c in cases)),execution=run,
        local_removal_still_fires=[dict(case=c['id'],rule=c['rule'],premise=c['premise'],removed=c['removed']) for c in cases if c['kind']=='local_premise_removal' and c.get('results',{}).get('hit')],
        full_removal_outcomes=dict(Counter('branch_'+str(c['results']['hit'])+'_head_'+str(c['results']['head'])+'_premise_'+str(c['results']['premise']) for c in cases if c['kind']=='full_support_removal' and len(c.get('results',{}))==3)),
        accepted_mismatch_count=sum(c.get('results',{}).get('consumer',False) for c in cases if c['kind']=='edge_argument_mismatch'))

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--xsb',action='store_true');ap.add_argument('--reuse',action='store_true')
    ap.add_argument('--out-dir',type=Path,default=ROOT/'examples/output/rule_exhaustive');args=ap.parse_args()
    out=args.out_dir.resolve();out.mkdir(parents=True,exist_ok=True)
    text=(ROOT/'SatVAL_rules.P').read_text(encoding='utf-8');m=WitnessModel(text)
    digest=hashlib.sha256(text.encode()).hexdigest()
    if args.reuse:
        data=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
        if data.get('rules_sha256')!=digest:raise ValueError('Refuse stale manifest')
    else:
        data=build(m,out);data['rules_sha256']=digest
    write_json(out/'manifest.json',data)
    run=run_xsb(m,data,out) if args.xsb else None
    write_json(out/'manifest.json',data)
    result=summarize(data,run);result['rules_sha256']=digest
    write_json(out/'summary.json',result);print(json.dumps(result,ensure_ascii=False,indent=2))
    return int(bool(run and (run['returncode'] or run['missing'] or run['errors'] or run['failures'])))

if __name__=='__main__':raise SystemExit(main())
