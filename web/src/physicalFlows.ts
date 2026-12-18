import type { Dict, Flow } from "./types";

const connectionKey = (flow: Flow) =>
  JSON.stringify([flow.kind, flow.source, flow.target]);

/** Join presentation only. The saved design and calculated facts remain intact. */
export function displayFlows(
  design: Flow[],
  computed: Flow[],
  metadata: Dict = {},
): Flow[] {
  const counts = new Map<string, number>();
  for (const flow of computed) {
    const key = connectionKey(flow);
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  const joined = new Set<string>();
  const projected = computed.map((flow) => {
    const key = connectionKey(flow);
    // Do not guess an RF direction if the same directed pair has multiple results.
    const matches =
      counts.get(key) === 1
        ? design.filter(
            (candidate) =>
              candidate.origin === "design" &&
              (candidate.kind === "rf" || candidate.kind === "isl") &&
              connectionKey(candidate) === key,
          )
        : [];
    const first = matches[0];
    const calculatedRoute = metadata[flow.id]?.route_offset;
    if (!first) return { ...flow, route_offset: calculatedRoute };
    for (const match of matches) joined.add(match.id);
    return {
      ...flow,
      id: first.id,
      computed_id: flow.id,
      design_flows: matches,
      source_handle: first.source_handle || flow.source_handle,
      target_handle: first.target_handle || flow.target_handle,
      crosses_boundaries: first.crosses_boundaries,
      route_offset: first.route_offset,
    };
  });
  return [...design.filter((flow) => !joined.has(flow.id)), ...projected];
}

export function isFlowSelected(flow: Flow, selected: string | null): boolean {
  return (
    flow.id === selected ||
    flow.computed_id === selected ||
    !!flow.design_flows?.some((design) => design.id === selected)
  );
}
