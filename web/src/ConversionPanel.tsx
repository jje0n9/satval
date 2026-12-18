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
        분석 연결 {report.static_count}개 · Data flow {report.logical_count}개 ·
        시나리오 계산 {report.scenario_count}개 · 주석 {report.annotation_count}
        개 · 운용 관계 {report.relationships.length}개
      </p>
      {report.logical_count > 0 && (
        <p className="hint">
          일반 Data flow는 DFD에 보존되며 분석·내보내기를 막지 않습니다. 이
          선만으로 통신 접근 권한을 가정하지 않습니다. 통신 세부 조건은 선택
          사항입니다.
        </p>
      )}
      <p className="hint">
        이름·배치·신뢰 경계·주석은 static.P의 DFD 주석에 보관되어 다시 가져올 때
        복원됩니다. RF·ISL 계산 결과는 실행 시 재생성됩니다.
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
                  static: "분석 반영",
                  annotation: "주석",
                  logical: "Data flow",
                  scenario: "시나리오 계산",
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
          <b>영역 속성</b>
          <span>
            지상국–위성 운용 관계
            <small>
              {relation.source} · {relation.target}
            </small>
            <code>{relation.fact}</code>
          </span>
        </button>
      ))}
      {!!report.diagram_only_nodes.length && (
        <p className="hint">
          화면 정보만 보관하는 요소: {report.diagram_only_nodes.join(", ")}
        </p>
      )}
      {!!report.opaque_statements.length && (
        <p className="hint">
          고급 Prolog 구문 {report.opaque_statements.length}개는 원문으로
          보존됩니다.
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
          static.P 다운로드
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
            코드 편집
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
              DFD에 적용
            </button>
            <button
              className="small"
              disabled={busy}
              onClick={() => setEditing(false)}
            >
              취소
            </button>
          </>
        )}
        <span className="hint">
          연결·속성·Entry·Target 변경이 DFD에 반영됩니다.
        </span>
      </div>
      {view.conversion.logical_count > 0 && (
        <p className="notice warning">
          일반 Data flow {view.conversion.logical_count}개는 DFD 복원용 주석으로
          보관됩니다. 해당 선만으로 분석용 통신 접근 사실을 생성하지 않습니다.
        </p>
      )}
      {editing ? (
        <textarea
          aria-label="static.P 코드"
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
