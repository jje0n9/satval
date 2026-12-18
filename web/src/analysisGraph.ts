export interface ProofNodeRecord {
  id: number;
  label: string;
  type: string;
  sparta_id?: string | null;
}
export interface ProofEdgeRecord {
  from: number;
  to: number;
}

// An RF attacker enters through the selected DFD unit even when the rule body
// consumes the attacker link directly instead of an entryPoint/1 fact.
export function entryEvidenceNodes(nodes: Array<ProofNodeRecord & {
  kind?: string; predicate?: string; arguments?: string[]; entry_id?: string; sources?: string[];
}>, entryId: string): number[] {
  return nodes.filter((node) => node.type === "LEAF" || node.kind === "LEAF")
    .filter((node) => node.entry_id === entryId ||
      (node.predicate === "supplierAccess" && node.arguments?.[2] === entryId &&
       node.sources?.includes("settings.attacker.supplier_accesses")) ||
      (node.predicate === "link" && node.arguments?.[1] === entryId &&
       node.sources?.some((source) => ["attacker_off_assumption", "satval_attacker_contact"].includes(source))))
    .map((node) => node.id);
}

// Traverse only recorded MulVAL dependencies. Keep the other premises of AND nodes visible.
export function goalEvidence(nodes: ProofNodeRecord[], edges: ProofEdgeRecord[], goal: number, entries: number[]) {
  const ids = new Set(nodes.map((n) => n.id));
  const premises = new Map<number, number[]>(), conclusions = new Map<number, number[]>();
  for (const { from, to } of edges) {
    if (!ids.has(from) || !ids.has(to)) continue;
    if (!premises.has(from)) premises.set(from, []);
    if (!conclusions.has(to)) conclusions.set(to, []);
    premises.get(from)!.push(to);
    conclusions.get(to)!.push(from);
  }
  function visit(seeds: number[], links: Map<number, number[]>, allowed: Set<number>) {
    const seen = new Set<number>();
    const pending = [...seeds];
    while (pending.length) {
      const id = pending.pop()!;
      if (seen.has(id) || !allowed.has(id)) continue;
      seen.add(id);
      for (const next of links.get(id) || []) pending.push(next);
    }
    return seen;
  }
  const supporting = visit([goal], premises, ids);
  const fromEntry = visit(entries, conclusions, supporting);
  return {
    nodes: nodes.filter((n) => supporting.has(n.id)),
    edges: edges.filter((e) => supporting.has(e.from) && supporting.has(e.to)),
    fromEntry,
  };
}

// MulVAL stores conclusion -> requirement. The UI displays requirement -> result.
// Collapsing helper nodes preserves dependencies; it does not invent a sequence.
export function proofDisplayGraph(
  nodes: ProofNodeRecord[],
  edges: ProofEdgeRecord[],
  visible?: number[],
) {
  const all = new Map(nodes.map((n) => [n.id, n]));
  const keep = new Set(visible ?? nodes.map((n) => n.id));
  const prerequisites = new Map<number, number[]>();
  for (const edge of edges) {
    if (!all.has(edge.from) || !all.has(edge.to)) continue;
    prerequisites.set(edge.from, [
      ...(prerequisites.get(edge.from) || []),
      edge.to,
    ]);
  }
  const pairs = new Map<string, { source: number; target: number }>();
  for (const target of keep) {
    const visit = (id: number, seen: Set<number>) => {
      if (seen.has(id)) return;
      const next = new Set([...seen, id]);
      for (const source of prerequisites.get(id) || []) {
        if (source === target) continue;
        if (keep.has(source))
          pairs.set(`${source}-${target}`, { source, target });
        else visit(source, next);
      }
    };
    visit(target, new Set());
  }
  const links = [...pairs.values()];
  const ranks = new Map<number, number>();
  const rank = (id: number, seen = new Set<number>()): number => {
    if (ranks.has(id)) return ranks.get(id)!;
    if (seen.has(id)) return 0;
    const parents = links.filter((e) => e.target === id).map((e) => e.source);
    const value = parents.length
      ? 1 + Math.max(...parents.map((p) => rank(p, new Set([...seen, id]))))
      : 0;
    ranks.set(id, value);
    return value;
  };
  const columns = new Map<number, ProofNodeRecord[]>();
  for (const node of nodes.filter((n) => keep.has(n.id))) {
    const r = rank(node.id);
    columns.set(r, [...(columns.get(r) || []), node]);
  }
  const height =
    Math.max(1, ...[...columns.values()].map((c) => c.length)) * 145;
  return {
    nodes: [...columns.entries()].flatMap(([r, column]) =>
      column.map((node, i) => ({
        ...node,
        position: {
          x: r * 325,
          y: (height - column.length * 145) / 2 + i * 145,
        },
      })),
    ),
    edges: links,
  };
}
