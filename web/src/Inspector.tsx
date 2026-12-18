import { useEffect, useState } from "react";
import {
  Crosshair,
  Flag,
  Plus,
  Trash2,
  Pencil,
  ArrowRight,
  SlidersHorizontal,
  Shield,
  X,
} from "lucide-react";
import { AssetIcon } from "./Canvas";
import { AssetSelect } from "./Forms";
import { SettingsForm } from "./Fields";
import { isFlowSelected } from "./physicalFlows";
import MissionRelations from "./MissionRelations";
import PublicSources from "./PublicSources";
import { HostAccounts, StorageProperties } from "./StorageProperties";
import GoalEditor from "./GoalEditor";
import {
  FLOW_KINDS,
  KINDS,
  type View,
  type Asset,
  type Boundary,
  type Catalog,
  type Command,
  type Dict,
} from "./types";

const structural = new Set([
  "attacker",
  "satellite",
  "groundStation",
  "componentOf",
  "attackerLocated",
  "attackGoal",
  "internalBusConnection",
  "hacl",
  "compLink",
]);
export default function Inspector({
  view,
  selected,
  catalog,
  command,
  modal,
  busy,
  close,
}: {
  view: View;
  selected: string | null;
  catalog: Catalog;
  command: Command;
  modal: (m: Dict) => void;
  busy: boolean;
  close: () => void;
}) {
  const asset = view.graph.nodes.find((n) => n.id === selected);
  const flow = view.graph.flows.find((f) => isFlowSelected(f, selected));
  const boundary = view.graph.boundaries.find((b) => b.id === selected);
  return (
    <aside className="inspector">
      <div className="panel-title">
        <SlidersHorizontal size={16} />
        속성
        <button
          className="icon-button inspector-close"
          aria-label="속성 패널 닫기"
          onClick={close}
        >
          <X size={16} />
        </button>
      </div>
      {asset ? (
        <AssetProperties
          key={asset.id}
          {...{ asset, view, catalog, command, modal, busy }}
        />
      ) : flow ? (
        <div className="inspector-content">
          <span className="eyebrow">CONNECTION</span>
          <h2>
            {flow.origin === "computed"
              ? "RF·ISL 물리 계산 결과"
              : FLOW_KINDS[flow.kind]}
          </h2>
          {flow.label && <h3>{flow.label}</h3>}
          {!!flow.crosses_boundaries?.length && (
            <div className="notice">
              신뢰 경계 {flow.crosses_boundaries.length}개를 통과하는
              흐름입니다.
            </div>
          )}
          <div className="flow-direction">
            <code>{flow.source}</code>
            <ArrowRight size={16} />
            <code>{flow.target}</code>
          </div>
          {flow.origin === "computed" ? (
            <>
              {!!flow.design_flows?.length && (
                <div className="merged-flow-design">
                  <p className="hint">
                    설계 흐름과 계산 결과를 하나의 선으로 표시합니다. 입력한
                    이름과 경로는 보관됩니다.
                  </p>
                  {flow.design_flows.map((design) => (
                    <div key={design.id}>
                      <p>
                        <b>입력한 흐름:</b>{" "}
                        {design.label || FLOW_KINDS[design.kind]}
                      </p>
                      {design.analysis_excluded !== true && (
                        <p className="notice warning">
                          입력한 흐름은 DFD에 보존됩니다. RF·ISL 통신 가능성은
                          단말 속성과 시나리오로 계산하며, 선만 그렸다는 이유로
                          실제 연결이나 공격 권한을 가정하지 않습니다.
                        </p>
                      )}
                      <button
                        disabled={busy}
                        onClick={() => modal({ type: "flow", flow: design })}
                      >
                        {design.analysis_excluded ? "주석 수정" : "흐름 수정"}
                      </button>
                      <button
                        className="subtle"
                        disabled={busy}
                        onClick={() =>
                          void command({ type: "delete_flow", id: design.id })
                        }
                      >
                        {design.analysis_excluded ? "주석 삭제" : "흐름 삭제"}
                      </button>
                    </div>
                  ))}
                </div>
              )}
              <div className="notice">
                {flow.component_level
                  ? "단말 선언과 호스트 통신 가능성을 결합한 구성요소 연결입니다."
                  : "외부 공격자와 통신 단말 사이의 통신 가능성입니다. 단말을 별도로 모델링한 공격자는 해당 송수신 요소에 연결됩니다."}
              </div>
              <p className="hint">
                선·라벨을 끌어 곡선 경로를 조정할 수 있습니다. 연결 대상과
                방향은 계산 결과를 따르며, 경로 이동은 분석 입력을 바꾸지
                않습니다.
              </p>
              <button
                disabled={busy || !flow.route_offset}
                onClick={() =>
                  void command({
                    type: "flow_route",
                    id: flow.id,
                    offset: null,
                  })
                }
              >
                경로 자동 정렬
              </button>
              <p>
                품질: {flow.quality === "frame" ? "프레임 호환" : "물리 연결"} ·{" "}
                {flow.evidence?.total_passes}개 접촉 구간
              </p>
              <p className="hint">
                {flow.source_host} → {flow.target_host} · {flow.direction}
              </p>
              <details open className="physical-evidence">
                <summary>계산 근거 · UTC</summary>
                {flow.evidence?.facts.map((fact) => (
                  <code key={fact}>{fact}</code>
                ))}
                {flow.derived_fact && <code>{flow.derived_fact}</code>}
                {flow.evidence?.windows.map((window, i) => (
                  <p key={i}>
                    {window.start}
                    <br />→ {window.end}
                  </p>
                ))}
              </details>
              <p className="hint">
                자동 계산된 선입니다. 단말의 RF·ISL 속성 또는 호스트 물리
                설정·분석 시간을 바꾸면 다시 계산됩니다. static.P에 계산 결과를
                고정하지 않습니다.
              </p>
            </>
          ) : (
            <>
              <p className="hint">
                {flow.origin === "design"
                  ? "프로젝트에 보관되는 설계선입니다. 물리적 통신 가능성을 의미하지 않습니다."
                  : "기존 분석 엔진의 입력 사실로 추출되는 연결입니다."}
              </p>
              {flow.arguments.length > 0 && (
                <p>프로토콜 / 포트: {flow.arguments.join(" · ")}</p>
              )}
              <button onClick={() => modal({ type: "flow", flow })}>
                <Pencil size={14} />
                연결 수정
              </button>
              <p className="hint">
                선·라벨을 끌면 경로가 바뀝니다. 양 끝점에 마우스를 올린 뒤 다른
                요소의 연결점으로 끌면 다시 연결됩니다.
              </p>
              <button
                disabled={busy || !flow.route_offset}
                onClick={() =>
                  void command({
                    type: "flow_route",
                    id: flow.id,
                    offset: null,
                  })
                }
              >
                경로 자동 정렬
              </button>
              <button
                className="danger subtle"
                onClick={() =>
                  void command({ type: "delete_flow", id: flow.id })
                }
              >
                <Trash2 size={14} />
                연결 삭제
              </button>
              <p className="hint">
                {flow.origin === "declared"
                  ? view.project.statements.find((s) => s.id === flow.id)
                      ?.fact && "static.P에 반영되는 연결입니다."
                  : flow.analysis_excluded
                    ? "분석에서 제외한 주석입니다. DFD 주석에 보관됩니다."
                    : ["rf", "isl"].includes(flow.kind)
                      ? "통신 가능성은 단말 속성과 시나리오로 계산합니다. 설계선 자체는 연결 성립을 보장하지 않습니다."
                      : "일반 Data flow입니다. 분석·내보내기가 가능하며, 통신 세부 조건은 선택 사항입니다."}
              </p>
            </>
          )}
        </div>
      ) : boundary ? (
        <BoundaryProperties
          key={JSON.stringify(boundary)}
          boundary={boundary}
          nodes={view.graph.nodes}
          command={command}
        />
      ) : (
        <div className="inspector-empty">
          <SlidersHorizontal size={27} />
          <h3>요소를 선택하세요</h3>
          <p>
            요소의 속성, 물리 설정과
            <br />
            공격 시작점·목표를 편집합니다.
          </p>
          <div className="mini-guide">
            <span>
              <b className="entry">ENTRY</b>공격 시작 위치
            </span>
            <span>
              <b className="target">TARGET</b>보호할 대상 자산
            </span>
          </div>
        </div>
      )}
    </aside>
  );
}
const modeLabels: Record<string, string> = {
  "": "미지정",
  nominal: "정상",
  safe: "안전",
  test: "시험",
};

function OperatingMode({
  asset,
  nodes,
  command,
  busy,
}: {
  asset: Asset;
  nodes: Asset[];
  command: Command;
  busy: boolean;
}) {
  const mode = asset.operating_mode ?? "";
  const byId = new Map(nodes.map((node) => [node.id, node]));
  const visited = new Set([asset.id]);
  let parent = byId.get(asset.parent_id ?? "");
  while (parent && parent.kind !== "satellite" && !visited.has(parent.id)) {
    visited.add(parent.id);
    parent = byId.get(parent.parent_id ?? "");
  }
  const satelliteMode = parent?.operating_mode ?? "";
  return (
    <section className="property-section">
      <label>
        {asset.kind === "satellite"
          ? "위성 운용 모드"
          : "이 구성요소의 운용 모드"}
        <select
          value={mode}
          disabled={busy}
          onChange={(e) =>
            void command({
              type: "operating_mode",
              id: asset.id,
              mode: e.target.value,
            })
          }
        >
          {Object.entries(modeLabels).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
          {mode && !Object.hasOwn(modeLabels, mode) && (
            <option value={mode}>{mode}</option>
          )}
        </select>
      </label>
      {parent?.kind === "satellite" && (
        <p className="hint">
          소속 위성 모드: {modeLabels[satelliteMode] ?? satelliteMode} (
          {parent.label})
        </p>
      )}
    </section>
  );
}

function AssetProperties({
  asset,
  view,
  catalog,
  command,
  modal,
  busy,
}: {
  asset: Asset;
  view: View;
  catalog: Catalog;
  command: Command;
  modal: (m: Dict) => void;
  busy: boolean;
}) {
  const [label, setLabel] = useState(asset.label);
  const [parent, setParent] = useState(asset.parent_id || "");
  const [dfd, setDfd] = useState(asset.dfd_type);
  const [tab, setTab] = useState("basic");
  useEffect(() => {
    setLabel(asset.label);
    setParent(asset.parent_id || "");
    setDfd(asset.dfd_type);
  }, [asset.label, asset.parent_id, asset.dfd_type]);
  const facts = view.project.statements.filter(
    (s) =>
      s.fact &&
      s.fact.arguments.includes(asset.id) &&
      !(
        asset.operating_mode !== undefined &&
        s.fact.predicate === "operatingMode"
      ) &&
      !structural.has(s.fact.predicate),
  );
  const physical = ["satellite", "ground_station", "attacker"].includes(
    asset.kind,
  );
  return (
    <>
      <div className="asset-heading">
        <span className={`big-icon kind-${asset.kind}`}>
          <AssetIcon kind={asset.kind} size={23} />
        </span>
        <div>
          <h2>{asset.label}</h2>
          <code>{asset.id}</code>
        </div>
      </div>
      <div className="property-tabs">
        <button
          className={tab === "basic" ? "active" : ""}
          onClick={() => setTab("basic")}
        >
          기본
        </button>
        <button
          className={tab === "security" ? "active" : ""}
          onClick={() => setTab("security")}
        >
          보안 속성
        </button>
        {physical && (
          <button
            className={tab === "physical" ? "active" : ""}
            onClick={() => setTab("physical")}
          >
            물리 설정
          </button>
        )}
      </div>
      <div className="inspector-content">
        {tab === "basic" && (
          <>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                await command({
                  type: "update_node",
                  id: asset.id,
                  label,
                  dfd_type: dfd,
                  spatial: true,
                });
              }}
            >
              <label>
                표시 이름
                <input
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                  required
                />
              </label>
              {!asset.container && (
                <label>
                  DFD 형태
                  <select value={dfd} onChange={(e) => setDfd(e.target.value)}>
                    {["process", "data_store", "external_entity"].map((k) => (
                      <option key={k} value={k}>
                        {KINDS[k]}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {!asset.container && (
                <p className="hint">
                  포함 영역:{" "}
                  {view.graph.nodes.find((n) => n.id === asset.parent_id)
                    ?.label || "영역 밖"}
                  <br />
                  요소를 영역 안팎으로 드래그해 변경하세요.
                </p>
              )}
              {asset.container && (
                <label className="inline-check">
                  <input
                    type="checkbox"
                    checked={asset.trust_boundary ?? true}
                    onChange={(e) =>
                      void command({
                        type: "update_node",
                        id: asset.id,
                        trust_boundary: e.target.checked,
                      })
                    }
                  />
                  이 자산 영역을 신뢰 경계로 표시
                </label>
              )}
              {asset.description && <p className="hint">{asset.description}</p>}
              <button className="full" disabled={busy}>
                기본 속성 적용
              </button>
            </form>
            {asset.operating_mode !== undefined && (
              <OperatingMode
                nodes={view.graph.nodes}
                {...{ asset, command, busy }}
              />
            )}
            {asset.onboard_functions !== undefined && (
              <section className="property-section">
                <h3>탑재 기능</h3>
                <div className="capabilities">
                  {Object.entries(catalog.onboard_functions).map(
                    ([name, label]) => (
                      <label key={name}>
                        <input
                          type="checkbox"
                          disabled={busy}
                          checked={
                            asset.onboard_functions?.includes(name) ?? false
                          }
                          onChange={(e) =>
                            void command({
                              type: "onboard_function",
                              id: asset.id,
                              function: name,
                              enabled: e.target.checked,
                            })
                          }
                        />
                        {label}
                      </label>
                    ),
                  )}
                </div>
              </section>
            )}
            {asset.storage && (
              <StorageProperties
                key={asset.id}
                nodes={view.graph.nodes}
                {...{ asset, catalog, command, busy }}
              />
            )}
            {["ground_station", "satellite"].includes(asset.kind) && (
              <MissionRelations
                key={asset.id}
                {...{ asset, view, command, busy }}
              />
            )}
            <section className="property-section">
              <h3>공격 시작점과 목표</h3>
              <div className="role-buttons">
                <button
                  className={asset.entry ? "role-entry active" : ""}
                  disabled={busy || asset.entry}
                  onClick={() => void command({ type: "entry", id: asset.id })}
                >
                  <Flag size={14} />
                  {asset.entry ? "Entry 설정됨" : "Entry 지정"}
                </button>
                <button
                  className={asset.target ? "role-target active" : ""}
                  disabled={busy || asset.target}
                  onClick={() => {
                    if (
                      !view.project.statements.some(
                        (s) => s.fact?.predicate === "attackGoal",
                      ) ||
                      confirm(
                        "Target을 변경하면 기존 공격 목표가 해제됩니다. 변경할까요?",
                      )
                    )
                      void command({ type: "target", id: asset.id });
                  }}
                >
                  <Crosshair size={14} />
                  {asset.target ? "Target 설정됨" : "Target 지정"}
                </button>
              </div>
              <p className="hint">
                Entry는 공격 시작 위치입니다. 공격자의 초기 능력은 ‘보안
                속성’에서 설정하세요.
              </p>
              {asset.target && (
                <GoalEditor {...{ asset, view, catalog, command, busy }} />
              )}
            </section>
            <section className="property-section">
              <h3>요소 관리</h3>
              <button
                className="danger full"
                onClick={() => {
                  if (
                    confirm(
                      `‘${asset.label}’와 소속 구성요소, 관련 연결·속성을 삭제할까요? 실행 취소할 수 있습니다.`,
                    )
                  )
                    void command({ type: "delete_node", id: asset.id });
                }}
              >
                <Trash2 size={14} />
                요소 삭제
              </button>
            </section>
          </>
        )}
        {tab === "security" && (
          <>
            {asset.kind === "satellite" && (
              <PublicSources
                asset={asset}
                groups={catalog.public_source_groups}
                {...{ command, busy }}
              />
            )}
            {asset.host_accounts !== undefined && (
              <HostAccounts {...{ asset, command, busy }} />
            )}
            <h3>기능 및 초기 능력</h3>
            <div className="capabilities">
              {Object.entries(catalog.capabilities).map(
                ([predicate, label]) => (
                  <label key={predicate}>
                    <input
                      type="checkbox"
                      disabled={busy}
                      checked={facts.some(
                        (s) =>
                          s.fact?.predicate === predicate &&
                          s.fact.arguments.length === 1,
                      )}
                      onChange={(e) =>
                        void command({
                          type: "capability",
                          id: asset.id,
                          predicate,
                          enabled: e.target.checked,
                        })
                      }
                    />
                    {label}
                  </label>
                ),
              )}
            </div>
            <section className="property-section">
              <div className="section-title">
                <h3>서비스·취약점·프로토콜</h3>
                <button
                  className="icon-button"
                  title="보안 속성 추가"
                  aria-label="보안 속성 추가"
                  onClick={() => modal({ type: "fact", asset })}
                >
                  <Plus size={17} />
                </button>
              </div>
              <p className="hint">
                자격증명·물리 접근 등 초기 조건도 속성으로 추가할 수 있습니다.
              </p>
              {facts
                .filter(
                  (s) =>
                    !Object.hasOwn(asset.public_sources ?? {}, s.id) &&
                    !Object.hasOwn(asset.host_accounts ?? {}, s.id) &&
                    !(
                      s.fact!.predicate in catalog.capabilities &&
                      s.fact!.arguments.length === 1
                    ),
                )
                .map((s) => (
                  <div className="fact-row" key={s.id}>
                    <div>
                      <strong>
                        {catalog.fact_forms[s.fact!.predicate]?.[0] ||
                          s.fact!.predicate}
                      </strong>
                      <code>{s.fact!.arguments.join(", ")}</code>
                    </div>
                    <button
                      className="icon-button"
                      aria-label={`${s.fact!.predicate} 수정`}
                      onClick={() =>
                        modal({ type: "fact", asset, statement: s })
                      }
                    >
                      <Pencil size={13} />
                    </button>
                    <button
                      className="icon-button danger"
                      aria-label={`${s.fact!.predicate} 삭제`}
                      onClick={() =>
                        void command({ type: "delete_fact", id: s.id })
                      }
                    >
                      <XSmall />
                    </button>
                  </div>
                ))}
              <button
                className="full subtle"
                onClick={() => modal({ type: "fact", asset })}
              >
                <Plus size={14} />
                속성 추가
              </button>
            </section>
          </>
        )}
        {tab === "physical" && (
          <SettingsForm
            key={JSON.stringify(asset.physical)}
            initial={asset.physical || { id: asset.id }}
            kind={asset.kind}
            targets={view.graph.nodes
              .filter(
                (n) =>
                  n.id !== asset.id &&
                  n.physical &&
                  ["satellite", "ground_station", "attacker"].includes(n.kind),
              )
              .map((n) => ({ id: n.id, label: n.label }))}
            busy={busy}
            onSave={(config) =>
              command({ type: "physical", id: asset.id, config })
            }
          />
        )}
      </div>
    </>
  );
}
function XSmall() {
  return <Trash2 size={13} />;
}
function BoundaryProperties({
  boundary,
  nodes,
  command,
}: {
  boundary: Boundary;
  nodes: Asset[];
  command: Command;
}) {
  const [value, setValue] = useState(boundary);
  return (
    <div className="inspector-content">
      <span className="eyebrow">TRUST BOUNDARY</span>
      <h2>
        <Shield size={18} />
        신뢰 경계
      </h2>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          await command({
            type: "container_resize",
            id: value.id,
            label: value.label,
            width: value.width,
            height: value.height,
          });
        }}
      >
        <label>
          경계 이름
          <input
            value={value.label}
            onChange={(e) => setValue({ ...value, label: e.target.value })}
          />
        </label>
        <div className="field-grid">
          {(["width", "height"] as const).map((key) => (
            <label key={key}>
              {key === "width" ? "너비" : "높이"}
              <input
                type="number"
                min={key === "width" ? 220 : 180}
                value={value[key]}
                onChange={(e) =>
                  setValue({ ...value, [key]: Number(e.target.value) })
                }
              />
            </label>
          ))}
        </div>
        <p className="hint">
          경계의 제목·테두리·빈 내부를 끌면 내부 요소가 함께 이동합니다. 크기를
          줄이기 전에는 내부 요소가 새 경계 안에 들어가도록 배치하세요.
        </p>
        <h3>영역 안의 요소 · {boundary.members.length}</h3>
        <div className="contained-list">
          {boundary.members.map((id) => (
            <span key={id}>{nodes.find((n) => n.id === id)?.label || id}</span>
          ))}
          {!boundary.members.length && (
            <p className="hint">
              요소 전체를 영역 안으로 옮기면 자동으로 포함됩니다.
            </p>
          )}
        </div>
        <button className="full">경계 적용</button>
      </form>
      <button
        className="danger full subtle"
        onClick={() =>
          void command({ type: "delete_boundary", id: boundary.id })
        }
      >
        <Trash2 size={14} />
        경계 삭제 · 내부 요소 유지
      </button>
    </div>
  );
}
