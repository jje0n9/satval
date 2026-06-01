from typing import Dict, List, Tuple

from .models import Node

# Predicates to skip even if they are OR/derived nodes
# (too low-level or infrastructure-like to show in scenario summary)
_SKIP_PREDICATES = (
    "linkCapable(", "linkCapableAt(",
    "linkPrecedes(", "linkWindowPrecedes(", "linkWindowOverlaps(", "vulExists(",
    "compLinkCapable(", "compLinkCapableAt(",
    "uplinkAccessWindow(", "gsUplinkOverlapOpportunity(", "temporalCrosslinkStep(", "crosslinkHopCompAt(",
    "relayContact(", "relayReachable(",
    "relayCompromisedNeighbor(", "crosslinkProtocolKnowledge(", "trustedCrosslinkNeighbor(",
    "rfLinkProto(", "rfUplinkCmdProto(",
    "attackerLocated(", "hasRFTransmitter(", "hasRFReceiver(",
    "hasJammer(", "hasSDR(", "hasCryptoCapability(",
    "osintAvailable(", "networkServiceInfo(", "spaceProtocolInfo(",
    "protocolWeakness(", "componentOf(", "hacl(",
    "host(", "attacker(", "satellite(", "groundStation(",
    "compLink(", "connect(", "advances(",
    "resourceReady(",
    "canUseRFTransmitter(", "canUseRFReceiver(",
    "canUseJammer(", "canUseSDR(",
)



def _is_attack_sequence_node(node: Node) -> bool:
    if node.ntype == "LEAF":
        return False
    if node.label.startswith("RULE "):
        return False
    if any(node.label.startswith(p) for p in _SKIP_PREDICATES):
        return False
    return True


def attack_sequence_node_ids(path: List[int],
                             nodes: Dict[int, Node]) -> List[int]:
    """Return the label-deduplicated, phase-ordered display nodes."""
    selected: List[int] = []
    seen_labels: Set[str] = set()
    for nid in path:
        node = nodes[nid]
        if not _is_attack_sequence_node(node):
            continue
        if node.label in seen_labels:
            continue
        seen_labels.add(node.label)
        selected.append(nid)
    phase_rank = {phase: index for index, phase in enumerate(PHASE_ORDER)}
    return sorted(
        selected,
        key=lambda x: (
            phase_rank.get(_phase_for_label(nodes[x].label), len(PHASE_ORDER)),
            _phase_sort_key(x, nodes),
            x,
        ),
    )


PHASE_ORDER = [
    "Prerequisites",
    "Action",
    "Post-compromise",
    "Goal",
    "Other",
]

_PREDICATE_PHASE = {
    "exploitCodeFlaws": "Prerequisites",
    "componentFoothold": "Prerequisites",
    "activeScanRF": "Prerequisites",
    "reconCommsFacet": "Prerequisites",
    "reconCommsInfo": "Prerequisites",
    "reconRFLinkInfo": "Prerequisites",
    "canCaptureUplinkFrames": "Prerequisites",
    "uplinkExfil": "Prerequisites",
    "reconCommandingInfo": "Prerequisites",
    "protocolOriginWeak": "Prerequisites",
    "protocolControlPlaneExposed": "Prerequisites",
    "rogueGroundAccess": "Prerequisites",
    "spoofRF": "Action",
    "netAccess": "Post-compromise",
    "execCode": "Post-compromise",
    "busSegregationExploit": "Post-compromise",
    "crosslinkHopComp": "Post-compromise",
    "lateralMovementComp": "Goal",
}

_PREDICATE_ORDER = {
    name: index
    for index, name in enumerate([
        "exploitCodeFlaws",
        "componentFoothold",
        "activeScanRF",
        "reconCommsFacet",
        "reconCommsInfo",
        "reconRFLinkInfo",
        "canCaptureUplinkFrames",
        "uplinkExfil",
        "reconCommandingInfo",
        "protocolOriginWeak",
        "protocolControlPlaneExposed",
        "rogueGroundAccess",
        "spoofRF",
        "netAccess",
        "execCode",
        "busSegregationExploit",
        "crosslinkHopComp",
        "lateralMovementComp",
    ])
}


def _predicate_name(label: str) -> str:
    return label.split("(", 1)[0].strip()


def _phase_for_label(label: str) -> str:
    return _PREDICATE_PHASE.get(_predicate_name(label), "Other")


def _phase_sort_key(nid: int, nodes: Dict[int, Node]) -> Tuple[int, str]:
    label = nodes[nid].label
    pred = _predicate_name(label)
    return (_PREDICATE_ORDER.get(pred, 10_000), label)


def _impact_sort_key(nid: int, nodes: Dict[int, Node]) -> Tuple[int, int, str, int]:
    label = nodes[nid].label
    phase_rank = {phase: index for index, phase in enumerate(PHASE_ORDER)}
    phase = _phase_for_label(label)
    pred = _predicate_name(label)
    return (
        phase_rank.get(phase, len(PHASE_ORDER)),
        _PREDICATE_ORDER.get(pred, 10_000),
        label,
        nid,
    )


