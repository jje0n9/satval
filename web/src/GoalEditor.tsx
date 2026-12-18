import { useEffect, useState } from "react";
import { AssetSelect } from "./Forms";
import type { Asset, Catalog, Command, View } from "./types";

export default function GoalEditor({
  asset,
  view,
  catalog,
  command,
  busy,
}: {
  asset: Asset;
  view: View;
  catalog: Catalog;
  command: Command;
  busy: boolean;
}) {
  const goals = view.project.statements
    .filter((s) => s.fact?.predicate === "attackGoal")
    .map((s) => s.fact!.arguments[0]);
  const current = goals.join("\n");
  const actors = view.graph.nodes.filter((n) => n.kind === "attacker");
  const templates = catalog.goal_templates;
  const parse = () => {
    const match = current.trim().match(/^([a-z]\w*)\(([^()]*)\)$/);
    const template = templates.find((t) => t.id === match?.[1]);
    const args = match?.[2].split(",").map((a) => a.trim()) || [];
    if (
      !template ||
      args.length !== template.arguments.length ||
      args[template.arguments.indexOf("target")] !== asset.id
    )
      return null;
    const attackerIndex = template.arguments.indexOf("attacker");
    if (attackerIndex >= 0 && !actors.some((n) => n.id === args[attackerIndex]))
      return null;
    return {
      kind: template.id,
      attacker: args[attackerIndex] || actors[0]?.id || "",
    };
  };
  const initial = parse();
  const [advanced, setAdvanced] = useState(!!current && !initial);
  const [kind, setKind] = useState(initial?.kind || templates[0]?.id || "");
  const [attacker, setAttacker] = useState(
    initial?.attacker || actors[0]?.id || "",
  );
  const [text, setText] = useState(current);
  useEffect(() => {
    const loaded = parse();
    setText(current);
    setAdvanced(!!current && !loaded);
    setKind(loaded?.kind || templates[0]?.id || "");
    setAttacker(loaded?.attacker || actors[0]?.id || "");
  }, [current, asset.id]);
  const template = templates.find((t) => t.id === kind);
  const needsActor = template?.arguments.includes("attacker");
  const expression = template
    ? `${template.id}(${template.arguments.map((r) => (r === "attacker" ? attacker : asset.id)).join(", ")})`
    : "";
  return (
    <details className="goal-editor" open>
      <summary>Set attack goal</summary>
      <p className="hint">
        Target: <strong>{asset.label}</strong>. Selecting a goal does not add attack success or
        a vulnerability to the inputs.
      </p>
      {goals.length > 1 && (
        <p className="notice warning">
          {goals.length} current goals remain. Applying this selection replaces them with
          one selected goal.
        </p>
      )}
      <label className="inline-check">
        <input
          type="checkbox"
          checked={advanced}
          onChange={(e) => {
            setAdvanced(e.target.checked);
            if (e.target.checked && !text.trim()) setText(expression);
          }}
        />
        Advanced: enter goal expression
      </label>
      {advanced ? (
        <label>
          Goal expression
          <textarea
            aria-label="Goal expression"
            rows={3}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <span className="hint">
            Supports goals not in the list and existing advanced expressions. Enter one
            expression to apply.
          </span>
        </label>
      ) : (
        <>
          {needsActor && (
            <AssetSelect
              label="Attacker"
              nodes={actors}
              value={attacker}
              change={setAttacker}
            />
          )}
          <label>
            Desired attack outcome
            <select value={kind} onChange={(e) => setKind(e.target.value)}>
              {templates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.label}
                </option>
              ))}
            </select>
          </label>
          <p className="hint">{template?.description}</p>
          {needsActor && !actors.length && (
            <p className="form-error">Add an attacker element first.</p>
          )}
          <details>
            <summary>View generated analysis expression</summary>
            <code>{expression}</code>
          </details>
        </>
      )}
      <button
        disabled={
          busy ||
          (advanced ? !text.trim() : !template || (!!needsActor && !attacker))
        }
        onClick={() =>
          void command(
            advanced
              ? { type: "target", id: asset.id, goal: text }
              : { type: "target", id: asset.id, goal_kind: kind, attacker },
          )
        }
      >
        Apply attack goal
      </button>
    </details>
  );
}
