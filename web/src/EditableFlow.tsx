import { useEffect, useRef, useState, type PointerEvent } from "react";
import {
  BaseEdge,
  EdgeLabelRenderer,
  getBezierPath,
  useReactFlow,
  type EdgeProps,
} from "@xyflow/react";
import type { Command } from "./types";

type Point = { x: number; y: number };

export default function EditableFlow(props: EdgeProps) {
  const { getZoom } = useReactFlow();
  const saved = props.data?.route_offset as Point | undefined;
  const [preview, setPreview] = useState<Point | null>(null);
  const dragging = useRef<{
    pointer: number;
    x: number;
    y: number;
    offset: Point;
    zoom: number;
    moved: boolean;
  } | null>(null);
  useEffect(() => setPreview(null), [saved?.x, saved?.y]);
  const middle = {
    x: (props.sourceX + props.targetX) / 2,
    y: (props.sourceY + props.targetY) / 2,
  };
  let [path, x, y] = getBezierPath(props);
  let offset = preview || saved;
  if (!offset && props.data?.reciprocal) {
    const dx = props.targetX - props.sourceX,
      dy = props.targetY - props.sourceY;
    const length = Math.hypot(dx, dy) || 1;
    offset = { x: (-dy / length) * 65, y: (dx / length) * 65 };
  }
  if (offset) {
    path = `M ${props.sourceX},${props.sourceY} Q ${middle.x + offset.x},${middle.y + offset.y} ${props.targetX},${props.targetY}`;
    x = middle.x + offset.x / 2;
    y = middle.y + offset.y / 2;
  }
  const command = props.data?.command as Command;
  const select = props.data?.select as (id: string) => void;
  const pointerDown = (e: PointerEvent<Element>) => {
    if (e.button !== 0 || props.data?.busy || props.data?.readOnly) return;
    e.stopPropagation();
    e.currentTarget.setPointerCapture(e.pointerId);
    dragging.current = {
      pointer: e.pointerId,
      x: e.clientX,
      y: e.clientY,
      offset: offset || { x: 2 * (x - middle.x), y: 2 * (y - middle.y) },
      zoom: getZoom(),
      moved: false,
    };
  };
  const pointerMove = (e: PointerEvent<Element>) => {
    const drag = dragging.current;
    if (!drag || drag.pointer !== e.pointerId) return;
    const dx = e.clientX - drag.x,
      dy = e.clientY - drag.y;
    if (Math.hypot(dx, dy) < 3 && !drag.moved) return;
    drag.moved = true;
    setPreview({
      x: drag.offset.x + (2 * dx) / drag.zoom,
      y: drag.offset.y + (2 * dy) / drag.zoom,
    });
  };
  const pointerUp = async (e: PointerEvent<Element>) => {
    const drag = dragging.current;
    if (!drag || drag.pointer !== e.pointerId) return;
    dragging.current = null;
    e.stopPropagation();
    e.currentTarget.releasePointerCapture(e.pointerId);
    select(props.id);
    if (drag.moved) {
      const next = {
        x: drag.offset.x + (2 * (e.clientX - drag.x)) / drag.zoom,
        y: drag.offset.y + (2 * (e.clientY - drag.y)) / drag.zoom,
      };
      await command({ type: "flow_route", id: props.id, offset: next });
    }
    setPreview(null);
  };
  const handlers = {
    onPointerDown: pointerDown,
    onPointerMove: pointerMove,
    onPointerUp: pointerUp,
    onPointerCancel: () => {
      dragging.current = null;
      setPreview(null);
    },
  };
  return (
    <>
      <BaseEdge
        id={props.id}
        path={path}
        markerEnd={props.markerEnd}
        style={props.style}
        interactionWidth={0}
      />
      <path
        className={`flow-drag-path nodrag nopan ${props.data?.computed ? "computed" : ""}`}
        d={path}
        fill="none"
        stroke="transparent"
        strokeWidth={22}
        {...handlers}
      >
        <title>
          {props.data?.readOnly
            ? "Select to inspect analysis evidence for this connection"
            : props.data?.computed
              ? "Drag to move the path · click to inspect calculated evidence and contact times"
              : "Drag to move the flow path · reconnect an endpoint to another element"}
        </title>
      </path>
      <EdgeLabelRenderer>
        <button
          type="button"
          className={`flow-label nodrag nopan ${props.selected ? "selected" : ""} ${props.data?.computed ? "computed" : ""} ${props.data?.pathClass || ""}`}
          data-flow-id={props.id}
          disabled={Boolean(props.data?.busy)}
          style={{
            transform: `translate(-50%, -50%) translate(${x}px, ${y}px)`,
          }}
          aria-label={`${props.label || "    Data flow"} ${props.data?.readOnly ? "Analysis evidence" : "Move path"}`}
          title={
            props.data?.readOnly
              ? "Select to inspect analysis evidence for this connection"
              : props.data?.computed
                ? "Drag to move the path · click to inspect calculated evidence and contact times"
                : "Drag to move the path · select and drag an endpoint to reconnect"
          }
          {...handlers}
          onClick={(e) => {
            e.stopPropagation();
            select(props.id);
          }}
        >
          {props.selected && (
            <span className="flow-grip" aria-hidden>
              ⠿
            </span>
          )}
          {props.label}
        </button>
      </EdgeLabelRenderer>
    </>
  );
}
