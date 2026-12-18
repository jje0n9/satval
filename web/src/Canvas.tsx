import { useEffect, useMemo, useRef } from "react";
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  Handle,
  Position,
  NodeResizer,
  MarkerType,
  ConnectionMode,
  useNodesState,
  type NodeProps,
  type Node,
  type Edge,
  type ReactFlowInstance,
  type Connection,
} from "@xyflow/react";
import {
  Satellite,
  RadioTower,
  Radio,
  Database,
  Box,
  UserRound,
  Cpu,
  Shield,
} from "lucide-react";
import EditableFlow from "./EditableFlow";
import { isFlowSelected } from "./physicalFlows";
import {
  KINDS,
  FLOW_KINDS,
  type Asset,
  type View,
  type Command,
  type Dict,
} from "./types";

export function AssetIcon({
  kind,
  size = 18,
}: {
  kind: string;
  size?: number;
}) {
  const Icon =
    (
      {
        satellite: Satellite,
        ground_station: RadioTower,
        attacker: UserRound,
        radio: Radio,
        ground_transceiver: RadioTower,
        data_store: Database,
        mass_memory: Database,
        mission_database: Database,
        external_entity: Box,
      } as Record<string, typeof Cpu>
    )[kind] || Cpu;
  return <Icon size={size} />;
}
const sides = [Position.Right, Position.Bottom, Position.Left, Position.Top];
// Clockwise from the right. Keep the original four IDs for saved connections.
const rimPorts = Array.from({ length: 16 }, (_, i) => {
  const angle = (i * Math.PI) / 8;
  const side = sides[Math.round(i / 4) % 4];
  return {
    id: i % 4 === 0 ? side : "rim-" + i,
    side,
    x: 50 + 50 * Math.cos(angle),
    y: 50 + 50 * Math.sin(angle),
  };
});
function directionPort(dx: number, dy: number) {
  const index = Math.round((Math.atan2(dy, dx) * 8) / Math.PI);
  return rimPorts[(index + 16) % 16].id;
}
function Ports({
  label,
  perimeter = false,
}: {
  label: string;
  perimeter?: boolean;
}) {
  if (perimeter)
    return (
      <>
        {rimPorts.map(({ id, side, x, y }) => (
          <Handle
            key={id}
            id={id}
            type="source"
            position={side}
            className={
              id.startsWith("rim-") ? "rim-port intermediate" : "rim-port"
            }
            style={{
              left: x + "%",
              top: y + "%",
              right: "auto",
              bottom: "auto",
              transform: "translate(-50%, -50%)",
            }}
            aria-label={`${label} ${id} connection handle`}
          />
        ))}
      </>
    );
  return (
    <>
      {(
        [
          ["left", Position.Left],
          ["right", Position.Right],
          ["top", Position.Top],
          ["bottom", Position.Bottom],
        ] as const
      ).map(([id, position]) => (
        <Handle
          key={id}
          id={id}
          type="source"
          position={position}
          aria-label={`${label} ${id} connection handle`}
        />
      ))}
    </>
  );
}
function AssetNode({ data, selected }: NodeProps) {
  const n = data.asset as Asset;
  return (
    <div
      data-object={n.id}
      className={`dfd-element ${n.dfd_type} ${selected ? "selected" : ""} ${data.pathClass || ""}`}
    >
      <Ports
        label={n.label}
        perimeter={Boolean(data.perimeterPorts) && n.dfd_type === "process"}
      />
      <span className="dfd-badges">
        {n.entry && <b className="entry">ENTRY</b>}
        {n.target && <b className="target">TARGET</b>}
      </span>
      <strong>{n.label}</strong>
      {Boolean(data.showIds) && n.label !== n.id && <code>{n.id}</code>}
      {Boolean(data.pathSteps) && (
        <span className="dfd-path-steps">{String(data.pathSteps)}</span>
      )}
    </div>
  );
}
function ContainerNode({ id, data, selected }: NodeProps) {
  const n = data.asset as Asset | undefined;
  return (
    <>
      <NodeResizer
        isVisible={selected && !data.readOnly}
        lineStyle={{ pointerEvents: "none" }}
        minWidth={220}
        minHeight={180}
        onResizeEnd={(_, p) => (data.resize as (p: Dict) => void)(p)}
      />
      <div
        data-object={id}
        className={`dfd-container ${data.trust ? "trust" : ""} ${selected ? "selected" : ""} ${data.pathClass || ""}`}
      >
        <div className="container-header">
          {n ? <AssetIcon kind={n.kind} size={16} /> : <Shield size={15} />}
          <strong title={String(data.label)}>{String(data.label)}</strong>
          <span>
            {n ? KINDS[n.kind] || "system area" : "Trust boundary"}
            {n?.initialModeLabel && ` · Initial mode ${n.initialModeLabel}`}
          </span>
          {n?.entry && <b className="entry">ENTRY</b>}
          {n?.target && <b className="target">TARGET</b>}
        </div>
        {Boolean(data.empty) && (
          <div className="container-empty">
            Place components inside this area
          </div>
        )}
      </div>
      {Boolean(data.legacyPorts) && <Ports label={String(data.label)} />}
    </>
  );
}
const nodeTypes = { asset: AssetNode, container: ContainerNode };
const edgeTypes = { dfd: EditableFlow };

export default function Canvas({
  view,
  command,
  selected,
  select,
  selectedIds,
  selectMultiple,
  connect,
  ready,
  loadKey,
  busy,
  readOnly = false,
  restoreViewport = false,
  ariaLabel,
  trackViewport = false,
  nodeDragThreshold,
  perimeterPorts = false,
  showIds = true,
  containmentHint = "Place an element inside an area to set its containment",
  highlight,
}: {
  view: Pick<View, "graph">;
  command: Command;
  selected: string | null;
  select: (id: string | null) => void;
  selectedIds?: string[];
  selectMultiple?: (id: string) => void;
  connect: (c: Connection) => void;
  ready: (instance: ReactFlowInstance) => void;
  loadKey: number;
  busy: boolean;
  readOnly?: boolean;
  restoreViewport?: boolean;
  ariaLabel?: string;
  trackViewport?: boolean;
  nodeDragThreshold?: number;
  perimeterPorts?: boolean;
  showIds?: boolean;
  containmentHint?: string;
  highlight?: {
    nodeIds: string[];
    flowIds: string[];
    focusedNodeIds: string[];
    focusedFlowIds: string[];
    steps: Record<string, number[]>;
  };
}) {
  const instance = useRef<ReactFlowInstance | null>(null);
  const projected = useMemo(() => {
    const all: Record<string, Dict> = {};
    view.graph.nodes.forEach(
      (n) => (all[n.id] = { ...n, x: n.position.x, y: n.position.y }),
    );
    view.graph.boundaries.forEach(
      (b) => (all[b.id] = { ...b, container: true, trust_boundary: true }),
    );
    const depth = (id: string, seen = new Set<string>()): number => {
      if (seen.has(id) || !all[id]?.visual_parent_id) return 0;
      seen.add(id);
      return 1 + depth(all[id].visual_parent_id, seen);
    };
    return Object.values(all)
      .sort((a, b) => depth(a.id) - depth(b.id))
      .map((n) => {
        const parent = all[n.visual_parent_id];
        const asset = view.graph.nodes.find((a) => a.id === n.id);
        return {
          id: n.id,
          type: n.container ? "container" : "asset",
          position: { x: n.x - (parent?.x || 0), y: n.y - (parent?.y || 0) },
          parentId: parent?.id,
          style: { width: n.width, height: n.height },
          zIndex: n.container ? depth(n.id) : 10,
          selected: selectedIds ? selectedIds.includes(n.id) : selected === n.id,
          data: {
            asset,
            showIds,
            perimeterPorts,
            readOnly,
            pathClass: highlight
              ? highlight.focusedNodeIds.includes(n.id)
                ? "path-focus"
                : highlight.nodeIds.includes(n.id)
                  ? "path-used"
                  : "path-muted"
              : "",
            pathSteps: highlight?.steps[n.id]?.join(" · "),
            label: n.label,
            trust: n.trust_boundary,
            empty: !Object.values(all).some((a) => a.visual_parent_id === n.id),
            legacyPorts:
              n.container &&
              view.graph.flows.some(
                (f) => f.source === n.id || f.target === n.id,
              ),
            resize: async (p: Dict) => {
              if (
                !(await command({
                  type: "container_resize",
                  id: n.id,
                  x: p.x + (parent?.x || 0),
                  y: p.y + (parent?.y || 0),
                  width: p.width,
                  height: p.height,
                }))
              )
                setNodes(projected);
            },
          },
        };
      }) as Node[];
  }, [view, selected, selectedIds, readOnly, highlight, perimeterPorts, showIds]);
  const [nodes, setNodes, onNodesChange] = useNodesState(projected);
  useEffect(() => setNodes(projected), [projected, setNodes]);
  const edges = useMemo<Edge[]>(
    () =>
      view.graph.flows.map((f) => {
        const used = highlight?.flowIds.includes(f.id);
        const focused = highlight?.focusedFlowIds.includes(f.id);
        const color = highlight
          ? focused
            ? "#bc541b"
            : used
              ? "#157f78"
              : "#c5cdd5"
          : f.origin === "computed"
            ? "#238e9c"
            : "#718297";
        const src = view.graph.nodes.find((n) => n.id === f.source),
          tgt = view.graph.nodes.find((n) => n.id === f.target);
        const dx = (tgt?.position.x || 0) - (src?.position.x || 0),
          dy = (tgt?.position.y || 0) - (src?.position.y || 0);
        const horizontal = Math.abs(dx) > Math.abs(dy);
        const centerDx = dx + ((tgt?.width || 0) - (src?.width || 0)) / 2;
        const centerDy = dy + ((tgt?.height || 0) - (src?.height || 0)) / 2;
        const sourceHost = view.graph.nodes.find((n) => n.id === f.source_host);
        const targetHost = view.graph.nodes.find((n) => n.id === f.target_host);
        const spansHost =
          f.origin === "computed" &&
          sourceHost &&
          targetHost &&
          view.graph.nodes.some(
            (n) =>
              n.container &&
              n.id !== sourceHost.id &&
              n.id !== targetHost.id &&
              n.position.x >
                Math.min(sourceHost.position.x, targetHost.position.x) &&
              n.position.x <
                Math.max(sourceHost.position.x, targetHost.position.x),
          );
        const above = dx > 0;
        const routeY = spansHost
          ? above
            ? Math.min(sourceHost!.position.y, targetHost!.position.y) - 105
            : Math.max(
                sourceHost!.position.y + sourceHost!.height,
                targetHost!.position.y + targetHost!.height,
              ) + 105
          : null;
        const autoOffset =
          routeY !== null
            ? {
                x: 0,
                y:
                  2 *
                  (routeY -
                    (src!.position.y +
                      (above ? 0 : src!.height) +
                      (tgt!.position.y + (above ? 0 : tgt!.height))) /
                      2),
              }
            : undefined;
        return {
          id: f.id,
          source: f.source,
          target: f.target,
          type: "dfd",
          sourceHandle:
            (spansHost ? (above ? "top" : "bottom") : f.source_handle) ||
            (perimeterPorts &&
              src?.dfd_type === "process" &&
              directionPort(centerDx, centerDy)) ||
            (horizontal
              ? dx >= 0
                ? "right"
                : "left"
              : dy >= 0
                ? "bottom"
                : "top"),
          targetHandle:
            (spansHost ? (above ? "top" : "bottom") : f.target_handle) ||
            (perimeterPorts &&
              tgt?.dfd_type === "process" &&
              directionPort(-centerDx, -centerDy)) ||
            (horizontal
              ? dx >= 0
                ? "left"
                : "right"
              : dy >= 0
                ? "top"
                : "bottom"),
          selected: selectedIds ? selectedIds.includes(f.id) : isFlowSelected(f, selected),
          reconnectable: !readOnly && f.origin !== "computed",
          label: f.label || FLOW_KINDS[f.kind],
          zIndex: 5,
          data: {
            route_offset: f.route_offset || autoOffset,
            command,
            select,
            busy,
            readOnly,
            pathClass: highlight
              ? focused
                ? "path-focus"
                : used
                  ? "path-used"
                  : "path-muted"
              : "",
            computed: f.origin === "computed",
            reciprocal: view.graph.flows.some(
              (other) => other.source === f.target && other.target === f.source,
            ),
          },
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color,
          },
          style: {
            stroke: color,
            strokeDasharray:
              f.origin === "design" && f.analysis_excluded === true
                ? "5 4"
                : undefined,
            strokeWidth: focused
              ? 4
              : used
                ? 3
                : isFlowSelected(f, selected)
                  ? 2.5
                  : 1.3,
          },
        };
      }),
    [
      view,
      selected,
      selectedIds,
      busy,
      command,
      select,
      readOnly,
      highlight,
      perimeterPorts,
    ],
  );
  return (
    <div
      className={`canvas ${readOnly ? "readonly-canvas" : ""}`}
      aria-label={ariaLabel ?? (readOnly ? "Attack paths DFD" : "DFD canvas")}
    >
      <ReactFlow
        key={loadKey}
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        zIndexMode="manual"
        onNodesChange={onNodesChange}
        onInit={(i) => {
          instance.current = i;
          ready(i);
        }}
        fitView={!restoreViewport}
        fitViewOptions={{ padding: 0.1, maxZoom: 1 }}
        defaultViewport={restoreViewport || !readOnly ? view.graph.viewport : undefined}
        minZoom={0.15}
        maxZoom={2.5}
        nodesDraggable={!busy && !readOnly}
        nodeDragThreshold={nodeDragThreshold}
        nodesConnectable={!busy && !readOnly}
        edgesReconnectable={!busy && !readOnly}
        reconnectRadius={16}
        onReconnect={(edge, connection) => {
          void command({
            type: "reconnect_flow",
            id: edge.id,
            source: connection.source,
            target: connection.target,
            source_handle: connection.sourceHandle,
            target_handle: connection.targetHandle,
          });
        }}
        elementsSelectable={!busy}
        deleteKeyCode={null}
        multiSelectionKeyCode="Control"
        connectionMode={ConnectionMode.Loose}
        onNodeClick={(event, n) => {
          if (!readOnly && selectMultiple && (event.ctrlKey || event.metaKey)) selectMultiple(n.id);
          else select(n.id);
        }}
        onEdgeClick={(event, e) => {
          if (!readOnly && selectMultiple && (event.ctrlKey || event.metaKey)) selectMultiple(e.id);
          else select(e.id);
        }}
        onPaneClick={() => select(null)}
        onConnect={connect}
        onNodeDragStop={async (_event, _node, moved) => {
          const map = new Map(
            instance.current!.getNodes().map((n) => [n.id, n]),
          );
          moved.forEach((n) => map.set(n.id, n));
          const absolute = (n: Node): { x: number; y: number } => {
            const p = n.parentId ? map.get(n.parentId) : null;
            const offset = p ? absolute(p) : { x: 0, y: 0 };
            return { x: n.position.x + offset.x, y: n.position.y + offset.y };
          };
          if (
            !(await command({
              type: "layout",
              spatial: true,
              positions: Object.fromEntries(
                moved.map((n) => [n.id, absolute(n)]),
              ),
            }))
          )
            setNodes(projected);
        }}
        onMoveEnd={(e, viewport) => {
          if ((e || trackViewport) && !readOnly)
            void command({ type: "layout", viewport });
        }}
      >
        <Background color="#d7dfe6" gap={20} size={1} />
        <Controls showInteractive={false} />
        <MiniMap
          pannable
          zoomable
          nodeColor={(n) => (n.type === "container" ? "#eddddd" : "#8eacab")}
          maskColor="#f3f6f9aa"
        />
      </ReactFlow>
      {!nodes.length && (
        <div className="empty-canvas">
          <Cpu size={38} />
          <h2>Draw a system</h2>
          <p>
            Create satellite and ground-station areas, then place components inside them.
            <br />
            Connections show data flows between elements.
          </p>
        </div>
      )}
      {!readOnly && (
        <div className="canvas-legend">
          <span>
            <i />
                Data flow →
          </span>
          <span>
            <i className="annotation-line" />
            Excluded annotation
          </span>
          <span>
            <i className="trust-line" />
            Trust boundary
          </span>
          <span>{containmentHint}</span>
        </div>
      )}
    </div>
  );
}
