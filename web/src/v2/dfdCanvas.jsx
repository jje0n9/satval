import { createRoot } from "react-dom/client";
import Canvas from "../Canvas";

// Saved v2 projects use centre coordinates. The shared editor uses the upper left
// corner in canvas pixels. Convert only at the boundary between the two formats.
const scale = 2;
const dimensions = {
  proc: [104, 104],
  store: [136, 70],
  external: [128, 76],
  bound: [240, 190],
};

export function assetZone(group, groups) {
  if (group.layout) return group.layout;
  const i = groups.indexOf(group);
  return (
    [
      [16, 35, 263, 153],
      [296, 35, 208, 153],
      [16, 229, 488, 133],
    ][i] || [16, 392 + (i - 3) * 145, 488, 128]
  );
}

function contains(frame, point) {
  return (
    point.x >= frame.position.x &&
    point.y >= frame.position.y &&
    point.x <= frame.position.x + frame.width &&
    point.y <= frame.position.y + frame.height
  );
}

export function projectDfd(model, shape, modeLabel) {
  const frames = model.groups.map((group) => {
    const [x, y, w, h] = assetZone(group, model.groups);
    return {
      id: group.id,
      label: group.name,
      target: model.scenario.target === group.id,
      container: true,
      kind:
        { sat: "satellite", ground: "ground_station" }[group.kind] ||
        group.kind,
      initialModeLabel:
        group.kind === "sat"
          ? modeLabel(model.scenario.modes[group.id] || "Not specified")
          : undefined,
      width: w * scale,
      height: h * scale,
      position: { x: x * scale, y: y * scale },
    };
  });
  const units = model.nodes.map((n) => {
    const type = shape(n.st);
    const [width, height] =
      type === "bound" && n.size ? n.size : dimensions[type];
    return {
      id: n.id,
      label: n.name,
      entry: model.scenario.entry === n.id,
      target: model.scenario.target === n.id,
      width,
      height,
      container: type === "bound",
      trust_boundary: type === "bound",
      dfd_type: {
        proc: "process",
        store: "data_store",
        external: "external_entity",
      }[type],
      position: { x: n.x * scale - width / 2, y: n.y * scale - height / 2 },
    };
  });
  const containers = [...units.filter((n) => n.container), ...frames].sort(
    (a, b) => a.width * a.height - b.width * b.height,
  );
  for (const n of units) {
    const center = {
      x: n.position.x + n.width / 2,
      y: n.position.y + n.height / 2,
    };
    const parent = containers.find(
      (frame) =>
        frame !== n &&
        contains(frame, center) &&
        (!n.container ||
          (frame.width * frame.height > n.width * n.height &&
            contains(frame, n.position) &&
            contains(frame, {
              x: n.position.x + n.width,
              y: n.position.y + n.height,
            }))),
    );
    n.visual_parent_id = parent?.id;
  }
  const nodes = [...frames, ...units];
  const byId = new Map(model.nodes.map((n) => [n.id, n]));
  const flows = model.edges.map((f) => {
    let offset = f.route_offset;
    if (!offset && f.bend) {
      const a = byId.get(f.from),
        b = byId.get(f.to);
      const dx = b.x - a.x,
        dy = b.y - a.y;
      const factor = (scale * f.bend) / (Math.hypot(dx, dy) || 1);
      offset = { x: -dy * factor, y: dx * factor };
    }
    return {
      ...f,
      source: f.from,
      target: f.to,
      label: f.name,
      origin: "design",
      route_offset: offset,
    };
  });
  // The shared canvas draws trust boundaries using their own container renderer.
  const boundaries = units
    .filter((n) => n.trust_boundary)
    .map((n) => ({ ...n, x: n.position.x, y: n.position.y }));
  return {
    nodes: nodes.filter((n) => !n.trust_boundary),
    boundaries,
    flows,
    viewport: model.viewport,
  };
}

function writePosition(
  model,
  node,
  point,
  width = node.width,
  height = node.height,
) {
  const group = model.groups.find((g) => g.id === node.id);
  if (group) {
    group.layout = [
      point.x / scale,
      point.y / scale,
      width / scale,
      height / scale,
    ];
    return;
  }
  const unit = model.nodes.find((n) => n.id === node.id);
  unit.x = (point.x + width / 2) / scale;
  unit.y = (point.y + height / 2) / scale;
  if (node.trust_boundary) unit.size = [width, height];
}

// Apply the move in absolute coordinates once. Moving a visual container translates
// the children it had at drag start, including nested trust boundaries.
function moveNodes(model, graph, positions) {
  const rows = [...graph.nodes, ...graph.boundaries];
  const nodes = new Map(rows.map((n) => [n.id, n]));
  for (const n of rows) {
    let ancestor = n;
    while (ancestor && !positions[ancestor.id])
      ancestor = nodes.get(ancestor.visual_parent_id);
    if (!ancestor) continue;
    const delta = positions[ancestor.id];
    writePosition(model, n, {
      x: n.position.x + delta.x - ancestor.position.x,
      y: n.position.y + delta.y - ancestor.position.y,
    });
  }
}

export function mountDfd(
  host,
  { shape, modeLabel, select, selectMultiple, connect, canConnect, changed },
) {
  const root = createRoot(host);
  let instance, graph, model;
  async function command(op) {
    if (op.type === "layout") {
      if (op.viewport) model.viewport = op.viewport;
      if (op.positions) {
        const moved = [...graph.nodes, ...graph.boundaries].some((n) => {
          const p = op.positions[n.id];
          return (
            p &&
            (Math.abs(p.x - n.position.x) > 0.001 ||
              Math.abs(p.y - n.position.y) > 0.001)
          );
        });
        if (!moved) return true;
        moveNodes(model, graph, op.positions);
      }
    } else if (op.type === "container_resize") {
      const n = [...graph.nodes, ...graph.boundaries].find(
        (n) => n.id === op.id,
      );
      if (!n) return false;
      writePosition(model, n, op, op.width, op.height);
    } else {
      const flow = model.edges.find((f) => f.id === op.id);
      if (!flow) return false;
      if (op.type === "flow_route") flow.route_offset = op.offset;
      else if (op.type === "reconnect_flow" && canConnect(op.source, op.target))
        Object.assign(flow, {
          from: op.source,
          to: op.target,
          source_handle: op.source_handle,
          target_handle: op.target_handle,
        });
      else return false;
    }
    changed(op);
    return true;
  }
  return {
    render(nextModel, choosingScope = false, selectedIds = []) {
      model = nextModel;
      graph = projectDfd(model, shape, modeLabel);
      root.render(
        <Canvas
          view={{ graph }}
          selected={model.selected}
          selectedIds={choosingScope ? undefined : selectedIds}
          select={select}
          selectMultiple={choosingScope ? undefined : selectMultiple}
          command={command}
          connect={connect}
          ready={(i) => {
            instance = i;
          }}
          loadKey={0}
          busy={false}
          readOnly={choosingScope}
          ariaLabel={choosingScope ? "Scenario scope DFD" : "DFD canvas"}
          restoreViewport={Boolean(model.viewport)}
          trackViewport
          nodeDragThreshold={0}
          perimeterPorts
          showIds={false}
          containmentHint="Change the parent asset in Properties"
        />,
      );
    },
    showGroup(id) {
      const frame = graph.nodes.find((n) => n.id === id);
      if (frame && instance)
        void instance.fitBounds(
          { ...frame.position, width: frame.width, height: frame.height },
          { padding: 0.2 },
        );
    },
    point(event) {
      if (!instance) return null;
      const p = instance.screenToFlowPosition({
        x: event.clientX,
        y: event.clientY,
      });
      return { x: p.x / scale, y: p.y / scale };
    },
    unmount() {
      root.unmount();
    },
  };
}
