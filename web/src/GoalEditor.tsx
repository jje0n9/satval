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
      <summary>공격 목표 설정</summary>
      <p className="hint">
        대상: <strong>{asset.label}</strong>. 목표를 선택해도 공격 성공이나
        취약점이 입력에 추가되지는 않습니다.
      </p>
      {goals.length > 1 && (
        <p className="notice warning">
          현재 목표 {goals.length}개는 유지 중입니다. 적용하면 선택한 목표 한
          개로 교체됩니다.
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
        고급: 목표 식 직접 입력
      </label>
      {advanced ? (
        <label>
          목표 표현식
          <textarea
            aria-label="목표 표현식"
            rows={3}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <span className="hint">
            목록에 없는 목표와 기존 고급 식을 지원합니다. 적용할 식 한 개를
            입력하세요.
          </span>
        </label>
      ) : (
        <>
          {needsActor && (
            <AssetSelect
              label="공격자"
              nodes={actors}
              value={attacker}
              change={setAttacker}
            />
          )}
          <label>
            원하는 공격 결과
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
            <p className="form-error">공격자 요소를 먼저 추가하세요.</p>
          )}
          <details>
            <summary>생성되는 분석식 보기</summary>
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
        공격 목표 적용
      </button>
    </details>
  );
}
