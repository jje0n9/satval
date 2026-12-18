export type Dict = Record<string, any>;
export interface Fact {
  predicate: string;
  arguments: string[];
}
export interface Statement {
  id: string;
  source: string;
  fact: Fact | null;
}
export interface Project {
  schema_version: number;
  name: string;
  statements: Statement[];
  scenario: Dict;
  diagram: Dict;
  analysis: { target_ids: string[] };
  provenance: Dict;
  extensions: Dict;
}
export interface Asset {
  id: string;
  kind: string;
  label: string;
  dfd_type: string;
  parent_id?: string;
  operating_mode?: string;
  initialModeLabel?: string;
  onboard_functions?: string[];
  visual_parent_id?: string;
  container?: boolean;
  trust_boundary?: boolean;
  width: number;
  height: number;
  template?: string;
  description?: string;
  physical?: Dict;
  position: { x: number; y: number };
  entry: boolean;
  target: boolean;
  fact_ids?: string[];
  public_sources?: Record<string, string>;
  host_accounts?: Record<string, string>;
  storage?: {
    host: string | null;
    path: string;
    materials: Record<string, string[]>;
    readers: string[];
    fact_ids: string[];
  };
}
export interface Flow {
  id: string;
  source: string;
  target: string;
  kind: string;
  arguments: string[];
  origin: string;
  label?: string;
  source_handle?: string;
  target_handle?: string;
  route_offset?: { x: number; y: number };
  computed_id?: string;
  design_flows?: Flow[];
  analysis_excluded?: boolean;
  source_host?: string;
  target_host?: string;
  component_level?: boolean;
  direction?: string;
  quality?: string;
  evidence?: {
    facts: string[];
    windows: { start: string; end: string; duration_sec: number }[];
    total_passes: number;
  };
  derived_fact?: string;
  crosses_boundaries?: string[];
}
export interface Boundary {
  id: string;
  label: string;
  x: number;
  y: number;
  width: number;
  height: number;
  members: string[];
  visual_parent_id?: string;
}
export interface Relationship {
  id: string;
  source: string;
  target: string;
  kind: "ground_link";
}
export interface View {
  project: Project;
  graph: {
    nodes: Asset[];
    flows: Flow[];
    relationships: Relationship[];
    boundaries: Boundary[];
    viewport: { x: number; y: number; zoom: number };
  };
  issues: {
    severity: string;
    code: string;
    message: string;
    location: string;
  }[];
  static_text: string;
  static_export_text: string;
  physical_key: string;
  analysis_key: string;
  conversion: {
    relationships: (Relationship & { fact: string })[];
    flows: {
      id: string;
      source: string;
      target: string;
      label: string;
      status: string;
      fact: string | null;
    }[];
    unmapped_count: number;
    logical_count: number;
    scenario_count: number;
    annotation_count: number;
    static_count: number;
    diagram_only_nodes: string[];
    opaque_statements: string[];
  };
  scenario_text: string;
}
export type Command = (operation: Dict) => Promise<boolean>;
export interface Catalog {
  onboard_functions: Record<string, string>;
  storage_materials: Record<string, string>;
  public_source_groups: {
    label: string;
    items: Record<string, string>;
    advanced?: Record<string, string>;
  }[];
  goal_templates: {
    id: string;
    label: string;
    description: string;
    arguments: string[];
  }[];
  capabilities: Record<string, string>;
  fact_forms: Record<string, [string, string[]]>;
  component_templates: Record<
    string,
    {
      label: string;
      dfd_type: string;
      description: string;
      group: "space" | "ground" | "shared";
    }
  >;
  saved: { id: string; name: string; modified: number }[];
}
export const KINDS: Record<string, string> = {
  process: "Process",
  data_store: "Data store",
  external_entity: "External entity",
  satellite: "Satellite",
  ground_station: "Ground station",
  attacker: "Attacker",
  radio: "RF transceiver",
  component: "components",
};
export const FLOW_KINDS: Record<string, string> = {
  data_flow: "    Data flow",
  internal_bus: "Internal bus",
  network_access: "Network access",
  rf: "RF design annotation",
  isl: "ISL design annotation",
};
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!response.ok) {
    const data = await response
      .json()
      .catch(() => ({ detail: response.statusText }));
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail),
    );
  }
  return response.json();
}
export function download(data: Blob, name: string) {
  const url = URL.createObjectURL(data);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
