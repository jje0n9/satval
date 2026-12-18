"""Project one selected proof onto its saved DFD, without inventing links."""
from collections import defaultdict

from satval_project.prolog import parse_term
from risk_assessment.labels import _sparta_id_from_rule_label
from . import dfd, physical


def project_path(project, path, timing):
    graph = dfd.project_graph(project)
    graph['flows'].extend(physical.overlay(project, timing))
    assets = {n['id'] for n in graph['nodes']}
    nodes = {n['id']: n for n in path.get('proof_nodes', [])}
    terms = {i: parse_term(n['label']) for i, n in nodes.items() if n['type'] != 'AND'}
    children = defaultdict(list)
    for edge in path.get('proof_edges', []):
        if edge['from'] in nodes and edge['to'] in nodes:
            children[edge['from']].append(edge['to'])
    facts = {s.id: s.fact for s in project.facts}
    node_refs = {i: [a for a in t.arguments if a in assets] for i, t in terms.items() if t}
    flow_refs = defaultdict(list)
    for i, term in terms.items():
        if not term:
            continue
        for flow in graph['flows']:
            if flow['origin'] == 'declared':
                fact = facts.get(flow['id'])
                match = fact is not None and fact.render() == term.render()
            else:
                # A host-level contact alone cannot identify a particular terminal.
                args = term.arguments
                match = (flow['origin'] == 'computed' and term.predicate == 'compLinkCapable'
                         and len(args) == 6
                         and tuple(args[:5]) == (flow['source'], flow['source_host'], flow['target'],
                                          flow['target_host'], flow['direction'])
                         and (args[5] == flow['quality'] or (args[5] == 'phys' and flow['quality'] == 'frame')))
            if match:
                flow_refs[i].append(flow['id'])

    steps = {}
    for i, node in nodes.items():
        if node['type'] != 'OR':
            continue
        rules = [nodes[c] for c in children[i] if nodes[c]['type'] == 'AND']
        techniques = sorted({sid for r in rules if (sid := _sparta_id_from_rule_label(r['label']))})
        term = terms.get(i)
        if not techniques and (not term or term.predicate != 'operationAccess'):
            continue
        requirements = list(dict.fromkeys(c for r in rules for c in children[r['id']]))
        steps[i] = dict(id=i, label=node['label'], techniques=techniques,
                        node_ids=node_refs.get(i, []), rules=[r['label'] for r in rules],
                        prerequisites=[nodes[c] for c in requirements])

    def ancestors(i, stop_at_steps=False, seen=None):
        seen = set() if seen is None else seen
        for c in children[i]:
            if c in seen:
                continue
            seen.add(c)
            if not stop_at_steps or c not in steps:
                ancestors(c, stop_at_steps, seen)
        return seen

    for i, step in steps.items():
        nearby = ancestors(i, True)
        step['flow_ids'] = sorted({fid for n in nearby for fid in flow_refs[n]})
        for flow in graph['flows']:
            if flow['id'] in step['flow_ids']:
                step['node_ids'].extend([flow['source'], flow['target']])
        step['node_ids'] = sorted(set(step['node_ids']))
        step['depends_on'] = sorted(nearby & steps.keys())
    # Stable dependency order is a reading aid, never a claim about wall-clock time.
    remaining, ordered = dict(steps), []
    while remaining:
        ready = [i for i, s in remaining.items() if not (set(s['depends_on']) & remaining.keys())]
        if not ready:
            ready = list(remaining)  # Defensive handling of legacy cyclic artifacts.
        for i in sorted(ready):
            ordered.append(remaining.pop(i))
    used_flows = sorted({fid for ids in flow_refs.values() for fid in ids})
    evidence = {flow['id']: [nodes[i] for i, ids in flow_refs.items() if flow['id'] in ids]
                for flow in graph['flows'] if flow['id'] in used_flows}
    mapped_hosts = set()
    for i in flow_refs:
        if flow_refs[i]:
            mapped_hosts.update(n for n in ancestors(i) if terms.get(n) and terms[n].predicate == 'linkCapable')
    unmapped = [nodes[i]['label'] for i, term in terms.items() if term and
                term.predicate in {'linkCapable', 'compLinkCapable', 'hacl', 'internalBusConnection'}
                and not flow_refs[i] and i not in mapped_hosts]
    return dict(graph=graph, flow_metadata=project.diagram.get('flow_metadata', {}),
                project_name=project.name, node_ids=sorted({a for refs in node_refs.values() for a in refs}),
                flow_ids=used_flows, flow_evidence=evidence, steps=ordered, unmapped_connections=unmapped)
