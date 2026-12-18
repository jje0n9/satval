import { useState } from "react";
import { download, type Command, type View } from "./types";

export function ConversionPanel({
  view,
  select,
}: {
  view: View;
  select: (id: string) => void;
}) {
  const report = view.conversion;
  return (
    <div className="conversion-report">
      <p>
        {report.static_count} analysis connections · {report.logical_count} data flows ·{" "}
        {report.scenario_count} scenario calculations · {report.annotation_count} annotations ·{" "}
        {report.relationships.length} operational relationships
      </p>
      {report.logical_count > 0 && (
        <p className="hint">
          Generic data flows remain in the DFD and do not block analysis or export. A
          line alone does not imply communication access. Communication details are
          optional.
        </p>
      )}
      <p className="hint">
        Names, layout, trust boundaries, and annotations are stored in static.P DFD comments
        and restored on import. Calculated RF/ISL results are regenerated on execution.
      </p>
      {report.flows.map((flow) => (
        <button
          className={`conversion-row ${flow.status}`}
          key={flow.id}
          onClick={() => select(flow.id)}
        >
          <b>
            {
              (
                {
                  static: "Included in analysis",
                  annotation: "Annotation",
                  logical: "Data flow",
                  scenario: "Scenario calculation",
                } as Record<string, string>
              )[flow.status]
            }
          </b>
          <span>
            {flow.label}
            <small>
              {flow.source} → {flow.target}
            </small>
            {flow.fact && <code>{flow.fact}</code>}
          </span>
        </button>
      ))}
      {report.relationships.map((relation) => (
        <button
          className="conversion-row static"
          key={relation.id}
          onClick={() => select(relation.source)}
        >
          <b>Area properties</b>
          <span>
            Ground-station and satellite operational relationship
            <small>
              {relation.source} · {relation.target}
            </small>
            <code>{relation.fact}</code>
          </span>
        </button>
      ))}
      {!!report.diagram_only_nodes.length && (
        <p className="hint">
          Diagram-only elements: {report.diagram_only_nodes.join(", ")}
        </p>
      )}
      {!!report.opaque_statements.length && (
        <p className="hint">
          {report.opaque_statements.length} advanced Prolog statements are preserved verbatim.
        </p>
      )}
    </div>
  );
}

export function StaticEditor({
  view,
  command,
  busy,
}: {
  view: View;
  command: Command;
  busy: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState("");
  return (
    <div className="static-editor">
      <div className="static-editor-actions">
        <button
          className="small"
          onClick={() =>
            download(
              new Blob([view.static_export_text], {
                type: "text/plain;charset=utf-8",
              }),
              "static.P",
            )
          }
        >
          Download static.P
        </button>
        {!editing ? (
          <button
            className="small"
            disabled={busy}
            onClick={() => {
              setText(view.static_text);
              setEditing(true);
            }}
          >
            Edit code
          </button>
        ) : (
          <>
            <button
              className="small primary"
              disabled={busy}
              onClick={async () => {
                if (await command({ type: "static_source", text }))
                  setEditing(false);
              }}
            >
              Apply to DFD
            </button>
            <button
              className="small"
              disabled={busy}
              onClick={() => setEditing(false)}
            >
              Cancel
            </button>
          </>
        )}
        <span className="hint">
          Connection, property, Entry, and Target changes are applied to the DFD.
        </span>
      </div>
      {view.conversion.logical_count > 0 && (
        <p className="notice warning">
          {view.conversion.logical_count} generic data flows are stored as annotations
          for DFD restoration. These lines alone do not create communication access facts
          for analysis.
        </p>
      )}
      {editing ? (
        <textarea
          aria-label="static.P code"
          value={text}
          onChange={(e) => setText(e.target.value)}
          spellCheck={false}
        />
      ) : (
        <pre>{view.static_text}</pre>
      )}
    </div>
  );
}
