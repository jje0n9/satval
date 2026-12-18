import { useState } from "react";
import { Plus, Search, Shield } from "lucide-react";
import { AssetIcon } from "./Canvas";
import { KINDS, type Catalog } from "./types";

const groups = {
  basic: "기본",
  space: "위성",
  ground: "지상국",
  shared: "공통",
};
export default function Palette({
  catalog,
  busy,
  add,
  boundary,
}: {
  catalog: Catalog;
  busy: boolean;
  add: (kind: string) => void;
  boundary: () => void;
}) {
  const [group, setGroup] = useState("space");
  const [query, setQuery] = useState("");
  const basic = Object.fromEntries(
    ["process", "data_store", "external_entity", "attacker"].map((key) => [
      key,
      {
        label: KINDS[key],
        dfd_type: key,
        description: "직접 이름과 속성을 지정하는 기본 DFD 요소",
        group: "basic",
      },
    ]),
  );
  const all = {
    ...basic,
    ...Object.fromEntries(
      Object.entries(catalog.component_templates).filter(
        ([, item]) => item.dfd_type !== "data_store",
      ),
    ),
  };
  const search = query.trim().toLocaleLowerCase();
  const items = Object.entries(all).filter(([key, item]) =>
    search
      ? `${key} ${item.label} ${item.description}`
          .toLocaleLowerCase()
          .includes(search)
      : item.group === group,
  );
  return (
    <>
      <div className="library-regions" aria-label="영역 추가">
        {["satellite", "ground_station"].map((kind) => (
          <button key={kind} disabled={busy} onClick={() => add(kind)}>
            <AssetIcon kind={kind} size={16} />
            {KINDS[kind]} 영역
            <Plus size={12} />
          </button>
        ))}
        <button disabled={busy} onClick={boundary}>
          <Shield size={16} />
          신뢰 경계
          <Plus size={12} />
        </button>
      </div>
      <div className="library-search">
        <Search size={14} />
        <input
          aria-label="구성요소 검색"
          placeholder="구성요소 검색"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {query && (
          <button aria-label="검색 지우기" onClick={() => setQuery("")}>
            ×
          </button>
        )}
      </div>
      <div className="library-tabs" role="tablist" aria-label="구성요소 분류">
        {Object.entries(groups).map(([key, label]) => (
          <button
            key={key}
            role="tab"
            aria-selected={!search && group === key}
            aria-controls="library-components"
            id={`library-${key}`}
            onClick={() => {
              setQuery("");
              setGroup(key);
            }}
          >
            {label}
          </button>
        ))}
      </div>
      <div
        className="library-results"
        id="library-components"
        role="tabpanel"
        aria-label={
          search
            ? "검색 결과"
            : `${groups[group as keyof typeof groups]} 구성요소`
        }
      >
        <span className="eyebrow">
          {search
            ? "전체 검색"
            : `${groups[group as keyof typeof groups]} 구성요소`}{" "}
          <b>{items.length}</b>
        </span>
        {items.map(([kind, item]) => (
          <button
            className="palette-item"
            key={kind}
            disabled={busy}
            title={item.description}
            onClick={() => add(kind)}
          >
            <span>
              <AssetIcon kind={item.dfd_type} size={16} />
            </span>
            <strong>{item.label}</strong>
            <Plus size={12} />
          </button>
        ))}
        {!items.length && <p className="hint">일치하는 구성요소가 없습니다.</p>}
      </div>
      <div className="palette-help">
        <p>
          영역 안에 요소를 배치하고 연결점을 이어 주세요. 경계의 빈 곳과 흐름의
          선·라벨을 끌어 옮길 수 있습니다.
        </p>
      </div>
    </>
  );
}
