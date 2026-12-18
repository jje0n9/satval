"""Flat Horn-term unification and bounded primitive-witness synthesis.

This constructs synthetic model witnesses, not evidence of real vulnerabilities
or physical availability. XSB independently executes the resulting ground facts.
"""
from __future__ import annotations
from collections import defaultdict
from dataclasses import dataclass
import itertools,re
from .inspect import parse

@dataclass(frozen=True)
class Term:
    name:str
    args:tuple[str,...]
    @property
    def sig(self):return f'{self.name}/{len(self.args)}'
    def render(self):return self.name+'('+', '.join(self.args)+')'

def variable(x):return bool(x) and (x[0].isupper() or x[0]=='_')
def terms(text):
    result=[];cursor=0
    for m in re.finditer(r'([a-z][A-Za-z0-9_]*)\(([^()]*)\)',text):
        if text[cursor:m.start()].strip(' ,\n\r\t'):raise ValueError('Unsupported term syntax: '+text)
        result.append(Term(m[1],tuple(x.strip() for x in m[2].split(','))))
        cursor=m.end()
    if text[cursor:].strip(' .\n\r\t'):raise ValueError('Unsupported term suffix: '+text)
    return result

def deref(x,env):
    while x in env and env[x]!=x:x=env[x]
    return x

def unify_value(a,b,env):
    a,b=deref(a,env),deref(b,env)
    if a==b:return True
    if variable(a):env[a]=b;return True
    if variable(b):env[b]=a;return True
    return False

def unify(a,b,env):
    if a.sig!=b.sig:return False
    return all(unify_value(x,y,env) for x,y in zip(a.args,b.args))

def subst(t,env):return Term(t.name,tuple(deref(x,env) for x in t.args))

def fresh(ts,prefix):
    mapping={};anon=itertools.count()
    def convert(x):
        if x=='_':return f'V{prefix}_anon{next(anon)}'
        if variable(x):return mapping.setdefault(x,f'V{prefix}_{len(mapping)}')
        return x
    return [Term(t.name,tuple(convert(x) for x in t.args)) for t in ts]

class SearchLimit(Exception):pass

class WitnessModel:
    def __init__(self,text):
        parsed,source=parse(text);self.source=source;self.rules=[];self.by_head=defaultdict(list)
        self.primitives={f'{p.name}/{p.arity}' for p in parsed.primitives}
        self.fixed=defaultdict(list)
        for line in text.splitlines():
            if re.match(r'^[a-z]\w*\([^()]*\)\.$',line) and not line.startswith(('primitive(','derived(','meta(')):
                t=terms(line)[0];self.fixed[t.sig].append(t)
        for i,c in enumerate(source,1):
            ts=fresh(terms(c.head)+terms(c.body),'r'+str(i))
            self.rules.append((ts[0],ts[1:]));self.by_head[ts[0].sig].append(i)
        self.cost={s:1 for s in self.primitives}
        for _ in range(len(self.rules)):
            changed=False
            for h,b in self.rules:
                score=1+sum(self.cost.get(t.sig,10000) for t in b)
                if score<self.cost.get(h.sig,10000):self.cost[h.sig]=score;changed=True
            if not changed:break
        for sig,ids in self.by_head.items():ids.sort(key=lambda i:sum(self.cost.get(t.sig,0) for t in self.rules[i-1][1]))
        self.actor_positions={}
        for m in re.finditer(r'primitive\((\w+)\(([^()]*)\)\)\.',text):
            indexes=[i for i,x in enumerate(m[2].split(',')) if x.strip() in ('_att','_attacker')]
            if indexes:self.actor_positions[m[1]]=indexes
        self.actor_positions['attacker']=[0]

    def consistent(self,facts,env,negative):
        # Actor scope and single-parent containment are independent model contracts.
        for t in facts:
            for p in self.actor_positions.get(t.name,[]):
                if not unify_value(t.args[p],'audit_actor',env):return False
        parents=[];states={}
        for original in facts:
            t=subst(original,env)
            if t.name=='componentOf':
                if t.args[0]==t.args[1]:return False
                for child,parent in parents:
                    if deref(child,env)==t.args[0] and not unify_value(parent,t.args[1],env):return False
                parents.append(t.args)
            if t.name in ('protocolAuthService','protocolConfService','protocolAntiReplay'):
                key=(t.name,*t.args[:3]);value=t.args[3]
                if key in states and not unify_value(value,states[key],env):return False
                states[key]=value
        for a,b in negative:
            if deref(a,env)==deref(b,env):return False
        return True

    def ground_domains(self,allterms,env):
        domains={('rfEndpoint',1):{'uplink','downlink'},
                 ('linkCapable',2):{'uplink','downlink','isl'},('linkCapable',3):{'phys','frame'},
                 ('spaceProtocolInfo',1):{'uplink','downlink','isl'}}
        required={}
        for t in allterms:
            for i,x in enumerate(t.args):
                allowed=domains.get((t.name,i))
                if not allowed:continue
                x=deref(x,env)
                if not variable(x):
                    if x not in allowed:return False
                else:required[x]=required.get(x,allowed)&allowed
        for x,allowed in required.items():
            if not allowed:return False
            env[x]=sorted(allowed)[0]
        return True

    def solve(self,goals,roots=(),budget=40000,max_depth=20):
        self.serial=itertools.count();self.steps=0;self.budget=budget
        def many(todo,env,facts,neg,proof,stack):
            self.steps+=1
            if self.steps>budget:raise SearchLimit()
            if not todo:
                yield env,facts,neg,proof;return
            goal,path,depth=todo[0];rest=todo[1:];g=subst(goal,env)
            if g.name=='satvalDistinct':
                if g.args[0]!=g.args[1]:yield from many(rest,env,facts,neg+[g.args],proof,stack)
                return
            choices=[]
            if g.sig in self.fixed:
                for f in self.fixed[g.sig]:
                    e=dict(env)
                    if unify(g,f,e):choices.append((e,f,None))
            elif g.sig in self.primitives:choices.append((dict(env),g,None))
            for e,f,_ in choices:
                fs=facts+[(f,path)]
                if self.consistent([x for x,_ in fs],e,neg):
                    yield from many(rest,e,fs,neg,proof,stack)
            if depth>=max_depth:return
            # Avoid recursively proving the same grounded/variant goal on one branch.
            normalized=g.name+'('+','.join('_' if variable(x) else x for x in g.args)+')'
            if stack.count(normalized)>=2:return
            for rid in self.by_head.get(g.sig,[]):
                h,*b=fresh([self.rules[rid-1][0],*self.rules[rid-1][1]],'s'+str(next(self.serial)))
                e=dict(env)
                if not unify(g,h,e):continue
                # Expansion keeps a per-goal ancestry, rather than blocking siblings.
                child_stack=stack+[normalized]
                for e2,fs,ns,ps in many([(t,path,depth+1) for t in b],e,facts,neg,proof+[(rid,h)],child_stack):
                    yield from many(rest,e2,fs,ns,ps,stack)
        try:
            for env,fs,neg,proof in many([(t,i,0) for i,t in enumerate(goals)],{},[],[],[],[]):
                # Unbound variables become distinct atoms. Values already unified
                # by shared arguments retain that identity across the whole proof.
                e=dict(env);counter=itertools.count(1)
                allterms=[*roots,*goals,*[t for t,_ in fs],*[t for _,t in proof]]
                if not self.ground_domains(allterms,e):continue
                for t in allterms:
                    for x in t.args:
                        x=deref(x,e)
                        if variable(x):e[x]='v'+str(next(counter))
                if not self.consistent([subst(t,e) for t,_ in fs],e,neg):continue
                return dict(status='witness',steps=self.steps,
                    roots=[subst(t,e).render() for t in roots],body=[subst(t,e).render() for t in goals],
                    facts=sorted({subst(t,e).render() for t,_ in fs if t.sig not in self.fixed}),
                    supports=[sorted({subst(t,e).render() for t,p in fs if p==i and t.sig not in self.fixed}) for i in range(len(goals))],
                    proof=[dict(rule=rid,head=subst(t,e).render()) for rid,t in proof],
                    fixed=sorted({subst(t,e).render() for t,_ in fs if t.sig in self.fixed}))
            return dict(status='no_witness_within_depth',steps=self.steps)
        except SearchLimit:return dict(status='search_budget',steps=self.steps)

    def rule_witness(self,rid,**kwargs):
        h,*b=fresh([self.rules[rid-1][0],*self.rules[rid-1][1]],'root')
        return self.solve(b,[h],**kwargs)

    def edge(self,producer,consumer,position,**kwargs):
        pp=fresh([self.rules[producer-1][0],*self.rules[producer-1][1]],'p')
        cc=fresh([self.rules[consumer-1][0],*self.rules[consumer-1][1]],'c')
        env={}
        if not unify(pp[0],cc[position+1],env):return dict(status='incompatible_constants')
        pp=[subst(t,env) for t in pp];cc=[subst(t,env) for t in cc]
        result=self.solve(pp[1:]+cc[1:position+1]+cc[position+2:],roots=[pp[0],cc[0],cc[position+1]],**kwargs)
        if result['status']=='witness':
            result['producer_body']=result['body'][:len(pp)-1]
            result['consumer_other_body']=result['body'][len(pp)-1:]
        return result
