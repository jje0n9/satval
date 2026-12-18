import type { Vertex } from "./proofLabels";

// Only object-reference arguments may refer to the DFD. A data kind or role
// can have exactly the same spelling as a user-assigned object ID.
const referencePositions: Record<string, number[]> = {
  asset: [0], componentOf: [0, 1], role: [0], func: [0],
  flow: [0, 1, 2], flowKind: [0], carries: [0], flowProtection: [0],
  stores: [0, 2], records: [0, 1], publiclyAvailable: [0], hasInterface: [0],
  authProcessorFor: [0, 1], groundRole: [0, 1], operatedBy: [0],
  credentialScope: [1], groundSessionScope: [1, 2], vpnSessionScope: [1, 2], serviceRightScope: [1], procurementOption: [1],
  entryPoint: [0], initialMode: [0], safeCallable: [0], safeModeFeature: [0],
  scenarioEvent: [0], link: [0, 1, 2], groundPath: [0, 1, 2], physicalOpportunity: [1],
  initialControl: [0],
  onboardCommandRoute: [0, 1, 2],
};

export function indexDfdEvidence(nodes: Vertex[], objectIds: Set<string>,
  flows: { id: string; source: string; target: string }[]) {
  const ends = new Map(flows.map(f => [f.id, [f.source, f.target]]));
  const evidence = new Map<string, number[]>();
  for (const n of nodes) {
    if (n.kind !== "LEAF" || !n.predicate) continue;
    const references = new Set([...(n.route_nodes || []), ...(n.route_flows || [])]);
    for (const pos of referencePositions[n.predicate] || []) {
      const id = n.arguments?.[pos];
      if (id) references.add(id);
    }
    for (const id of [...references]) {
      for (const end of ends.get(id) || []) references.add(end);
    }
    for (const id of references) {
      if (!objectIds.has(id) && !ends.has(id)) continue;
      if (!evidence.has(id)) evidence.set(id, []);
      evidence.get(id)!.push(n.id);
    }
  }
  return evidence;
}
