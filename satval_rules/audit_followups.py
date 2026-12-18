"""Resolve non-witness pairs and explain surviving deletion cases."""
from pathlib import Path
import json,argparse,hashlib
from .witness import WitnessModel,fresh,Term,terms,unify,subst
from .exhaustive import ground,scoped,call_body,run_xsb,write_json,ROOT


def build(m,data):
    cases=[];resolutions=[]
    for edge in data['edges']:
        p,c,j=edge['producer'],edge['consumer'],edge['premise'];eid=edge['id']
        if edge['status']=='incompatible_constants':
            pp=fresh([m.rules[p-1][0],*m.rules[p-1][1]],'p')
            cc=fresh([m.rules[c-1][0],*m.rules[c-1][1]],'c')
            gs=ground(pp+cc);gp=gs[:len(pp)];gc=gs[len(pp):]
            producer=f'edge_mid(CASE,{pp[0].render()}) :- '+call_body(pp[1:],'CASE','lc')+'.'
            body=[f'edge_mid(CASE,{t.render()})' if n==j else scoped(t,'CASE','lc') for n,t in enumerate(cc[1:])]
            consumer=f'edge_end(CASE,{cc[0].render()}) :- '+', '.join(body)+'.'
            cases.append(dict(id=f'constant_pair_{eid}',kind='incompatible_pair',prefix='lc',edge=eid,
                facts=[t.render() for t in gp[1:]+gc[1:j+1]+gc[j+2:] if t.name!='satvalDistinct'],
                queries={'producer':f'edge_mid(CASE,{gp[0].render()})','consumer':f'edge_end(CASE,{gc[0].render()})'},
                expected={'producer':True,'consumer':False},extra=[producer,consumer]))
            resolutions.append(dict(edge=eid,status='constant_mismatch',case=f'constant_pair_{eid}'))
        elif edge.get('witness',{}).get('status')!='witness':
            loose=WitnessModel((ROOT/'SatVAL_rules.P').read_text(encoding='utf-8'))
            loose.fixed.pop('nonSoftwareSupplyChainFacet/1',None)
            loose.ground_domains=lambda ts,env:True
            w=loose.edge(p,c,j,budget=40000,max_depth=24)
            if w['status']!='witness':raise RuntimeError(f'Unresolved pair {eid}: {w}')
            if 'nonSoftwareSupplyChainFacet(software_design)' in w['facts']:
                facts=[f for f in w['facts'] if f!='nonSoftwareSupplyChainFacet(software_design)']
                blocked=p if m.rules[p-1][0].name=='supplyChainOpportunity' else c
                root=w['roots'][0 if blocked==p else 1]
                cid=f'guarded_pair_{eid}'
                cases.append(dict(id=cid,kind='fixed_catalog_exclusion',facts=facts,extra=[],edge=eid,
                    queries={'blocked_branch':f'hit_{blocked}(CASE,{root})'},expected={'blocked_branch':False}))
                resolutions.append(dict(edge=eid,status='nonsoftware_catalog_excludes_software_design',case=cid,blocked_rule=blocked))
            elif any(f.startswith('rfEndpoint(') and f.endswith(', isl)') for f in w['facts']):
                cid=f'invalid_direction_pair_{eid}'
                cases.append(dict(id=cid,kind='invalid_input_boundary',facts=w['facts'],extra=[],edge=eid,
                    queries={'producer':f'hit_{p}(CASE,{w["roots"][0]})','consumer':f'hit_{c}(CASE,{w["roots"][1]})'},expected={'producer':True,'consumer':True}))
                resolutions.append(dict(edge=eid,status='requires_invalid_rf_isl_direction',case=cid,
                    note='Formal Horn execution accepts this input; typed RF model excludes it. Input validation finding.'))
            else:raise RuntimeError(f'Unclassified pair {eid}')
    for original in data['cases']:
        if original['kind']!='full_support_removal' or not original['results']['head']:continue
        rid=original['rule'];target=terms(data['rules'][rid-1]['witness']['roots'][0])[0]
        queries={};extra=[]
        for alternative in m.by_head[target.sig]:
            h,b=m.rules[alternative-1];env={}
            if unify(h,target,env):queries[f'r{alternative}']=f'hit_{alternative}(CASE,{target.render()})'
        cid='explain_'+original['id']
        cases.append(dict(id=cid,kind='deletion_alternative_producers',facts=original['facts'],queries=queries,
                          expected={f'r{rid}':original['results']['hit']},extra=extra,original=original['id']))
    return dict(cases=cases,resolutions=resolutions)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,default=ROOT/'examples/output/rule_exhaustive/manifest.json')
    parser.add_argument('--out-dir',type=Path,default=ROOT/'examples/output/rule_exhaustive_followups')
    args=parser.parse_args();out=args.out_dir;out.mkdir(parents=True,exist_ok=True)
    source=json.loads(args.manifest.read_text(encoding='utf-8'))
    text=(ROOT/'SatVAL_rules.P').read_text(encoding='utf-8')
    if hashlib.sha256(text.encode()).hexdigest()!=source['rules_sha256']:raise ValueError('Refuse stale manifest')
    m=WitnessModel(text);data=build(m,source)
    result=run_xsb(m,data,out)
    data['execution']=result;data['rules_sha256']=source['rules_sha256']
    write_json(out/'verification.json',data)
    print(json.dumps(result,indent=2));return int(bool(result['failures'] or result['errors'] or result['missing']))

if __name__=='__main__':raise SystemExit(main())
