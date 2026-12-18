from typing import Dict, Iterable, List, Optional, Set, Tuple

from .models import Node

def _proof_scenario_key(node_ids: Iterable[int]) -> Tuple[int, ...]:
    return tuple(sorted(set(node_ids)))


def enumerate_proof_scenarios(
    root_id: int,
    nodes: Dict[int, Node],
    children: Dict[int, List[int]],
    max_paths: Optional[int],
    max_depth: int,
) -> List[List[int]]:
    """Enumerate unordered AND/OR proof scenarios from goal to leaves.

    OR nodes select one deriving alternative. AND nodes require every child,
    but their children are combined as an unordered set of proof nodes, not as
    a linear attack sequence.
    """
    limit = max_paths if max_paths is not None and max_paths > 0 else 10**12
    alternatives = {nid: set(children.get(nid, [])) for nid, node in nodes.items()
                    if node.ntype == 'OR'}

    """
    OR  → branch (alternatives)
    AND → cartesian product of child paths (all required)
    """

    def add_scenario(out: List[Set[int]],
                     seen: Set[Tuple[int, ...]],
                     item: Set[int]) -> bool:
        if len(out) >= limit:
            return True
        # Shared prerequisites must use the same OR choice across all AND
        # branches. A plain set union otherwise invents a composite proof with
        # both alternatives, changing both scenario counts and risk scores.
        if any(len(alternatives[nid] & item) > 1 for nid in item if nid in alternatives):
            return False
        key = _proof_scenario_key(item)
        if key not in seen:
            seen.add(key)
            out.append(set(key))
        return len(out) >= limit

    def rec(nid: int, visited: Set[int], depth: int) -> List[Set[int]]:
        if nid in visited:
            return []
        if depth > max_depth:
            return []

        node = nodes[nid]
        ch = children.get(nid, [])

        if node.ntype == "LEAF" or not ch:
            return [{nid}]

        visited2 = visited | {nid}

        if node.ntype == "OR":
            res: List[Set[int]] = []
            seen: Set[Tuple[int, ...]] = set()
            for c in ch:
                for sp in rec(c, visited2, depth + 1):
                    merged = set(sp)
                    merged.add(nid)
                    if add_scenario(res, seen, merged):
                        return res
            return res

        # AND: cartesian product of alternatives, union of unordered requirements.
        child_scenario_lists: List[List[Set[int]]] = []
        for c in ch:
            sub = rec(c, visited2, depth + 1)
            if not sub:
                return []
            child_scenario_lists.append(sub)

        res: List[Set[int]] = [{nid}]
        for cp in child_scenario_lists:
            new_res: List[Set[int]] = []
            seen: Set[Tuple[int, ...]] = set()
            for base in res:
                for sp in cp:
                    merged = set(base)
                    merged.update(sp)
                    if add_scenario(new_res, seen, merged):
                        break
                if len(new_res) >= limit:
                    break
            res = new_res

        return res

    scenarios = rec(root_id, set(), 0)
    return [list(key) for key in sorted(_proof_scenario_key(s) for s in scenarios)]


def enumerate_paths(
    root_id: int,
    nodes: Dict[int, Node],
    children: Dict[int, List[int]],
    max_paths: Optional[int],
    max_depth: int,
) -> List[List[int]]:
    # LEGACY/UNUSED: kept for callers that still import enumerate_paths.
    return enumerate_proof_scenarios(root_id, nodes, children, max_paths, max_depth)


# ─────────────────────────────────────────────
