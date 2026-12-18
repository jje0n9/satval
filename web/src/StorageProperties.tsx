import { useState } from "react";
import { Plus, X } from "lucide-react";
import type { Asset, Catalog, Command } from "./types";

function IdList({
  title,
  description,
  label,
  placeholder,
  values,
  busy,
  change,
}: {
  title: string;
  description: string;
  label: string;
  placeholder: string;
  values: string[];
  busy: boolean;
  change: (id: string, enabled: boolean) => Promise<boolean>;
}) {
  const [draft, setDraft] = useState("");
  const id = draft.trim();
  return (
    <section className="property-section inventory-section" aria-label={title}>
      <h3>{title}</h3>
      <p className="hint">{description}</p>
      <ul className="inventory-list">
        {values.map((value) => (
          <li key={value}>
            <code>{value}</code>
            <button
              className="icon-button"
              aria-label={value + " 삭제"}
              disabled={busy}
              onClick={() => void change(value, false)}
            >
              <X size={14} />
            </button>
          </li>
        ))}
      </ul>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          if (await change(id, true)) setDraft("");
        }}
      >
        <label>
          {label}
          <input
            value={draft}
            placeholder={placeholder}
            required
            pattern="[a-z][A-Za-z0-9_]*"
            title="소문자로 시작하는 영문·숫자·밑줄"
            disabled={busy}
            onChange={(event) => setDraft(event.target.value)}
          />
        </label>
        <button disabled={busy || !id || values.includes(id)}>
          <Plus size={14} />
          추가
        </button>
      </form>
    </section>
  );
}

export function HostAccounts({
  asset,
  command,
  busy,
}: {
  asset: Asset;
  command: Command;
  busy: boolean;
}) {
  return (
    <IdList
      title="로컬 로그인 계정"
      label="계정 ID"
      placeholder="예: acct_operator"
      description="이 호스트에 존재하는 계정의 모델 ID를 입력하세요. 비밀번호는 필요하지 않습니다."
      values={[...new Set(Object.values(asset.host_accounts ?? {}))]}
      busy={busy}
      change={(account, enabled) =>
        command({ type: "host_account", id: asset.id, account, enabled })
      }
    />
  );
}

export function StorageProperties({
  asset,
  nodes,
  catalog,
  command,
  busy,
}: {
  asset: Asset;
  nodes: Asset[];
  catalog: Catalog;
  command: Command;
  busy: boolean;
}) {
  const store = asset.storage!;
  const [chosen, setChosen] = useState(
    () => Object.keys(store.materials)[0] ?? "",
  );
  const hosts = nodes.filter(
    (n) => n.host_accounts !== undefined && n.id !== asset.id,
  );
  const satellites = new Map(
    nodes.filter((n) => n.kind === "satellite").map((n) => [n.id, n.label]),
  );
  const entries = new Map(Object.entries(store.materials));
  for (const id of entries.keys())
    if (!satellites.has(id)) satellites.set(id, id);
  const satellite = satellites.has(chosen)
    ? chosen
    : (satellites.keys().next().value ?? "");
  const checked = entries.get(satellite) ?? [];
  const materials = new Map(Object.entries(catalog.storage_materials));
  for (const id of checked) if (!materials.has(id)) materials.set(id, id);
  return (
    <>
      <section
        className="property-section inventory-section"
        aria-label="위성별 보관 자료"
      >
        <h3>위성별 보관 자료</h3>
        <label>
          보관 호스트
          <select
            disabled={busy}
            value={store.host ?? ""}
            onChange={(e) => {
              const host = e.target.value;
              if (
                !store.fact_ids.length ||
                confirm("보관 자료와 권한을 선택한 호스트로 옮길까요?")
              )
                void command({ type: "storage_host", id: asset.id, host });
            }}
          >
            <option value="" disabled>
              호스트 선택
            </option>
            {hosts.map((n) => (
              <option key={n.id} value={n.id}>
                {n.label} · {n.id}
              </option>
            ))}
          </select>
        </label>
        <label>
          대상 위성
          <select
            disabled={!satellites.size || busy}
            value={satellite}
            onChange={(e) => setChosen(e.target.value)}
          >
            {!satellites.size && (
              <option value="">DFD에 위성을 추가하세요</option>
            )}
            {[...satellites].map(([id, name]) => (
              <option key={id} value={id}>
                {name} · 자료 {entries.get(id)?.length ?? 0}종
              </option>
            ))}
          </select>
        </label>
        {Array.from(materials, ([kind, label]) => (
          <label className="public-source-option" key={kind}>
            <input
              type="checkbox"
              disabled={busy || !store.host || !satellite}
              checked={checked.includes(kind)}
              onChange={(e) =>
                void command({
                  type: "storage_material",
                  id: asset.id,
                  satellite,
                  material: kind,
                  enabled: e.target.checked,
                })
              }
            />
            {label}
          </label>
        ))}
      </section>
      <IdList
        title="읽기 권한"
        label="읽을 수 있는 역할 ID"
        placeholder="예: operator"
        description="이 저장소 안의 모든 위성 자료에 적용됩니다. 권한이 다르면 저장소를 나누세요."
        values={store.readers}
        busy={busy || !store.host}
        change={(role, enabled) =>
          command({ type: "storage_reader", id: asset.id, role, enabled })
        }
      />
    </>
  );
}
