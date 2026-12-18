import assert from "node:assert/strict";
import test from "node:test";
import { displayFlows, isFlowSelected } from "../src/physicalFlows.ts";
import type { Flow } from "../src/types.ts";

const design = (changes: Partial<Flow> = {}): Flow => ({
  id: "design_downlink", origin: "design", kind: "rf", source: "ttc", target: "ground_radio",
  label: "텔레메트리", arguments: [], analysis_excluded: true,
  route_offset: {x: 20, y: -80}, source_handle: "bottom", target_handle: "top", ...changes,
});
const computed = (changes: Partial<Flow> = {}): Flow => ({
  id: "physical_downlink", origin: "computed", kind: "rf", source: "ttc", target: "ground_radio",
  label: "RF 다운링크", arguments: [], direction: "downlink", quality: "frame",
  evidence: {facts: ["linkCapable(sat, gs, downlink, frame)."], windows: [], total_passes: 1}, ...changes,
});

test("matching RF annotation becomes one calculated line without changing either input", () => {
  const annotations = [design()]; const results = [computed()];
  const before = structuredClone({annotations, results});
  const shown = displayFlows(annotations, results);
  assert.equal(shown.length, 1);
  assert.equal(shown[0].id, annotations[0].id);
  assert.equal(shown[0].origin, "computed");
  assert.equal(shown[0].label, "RF 다운링크");
  assert.equal(shown[0].design_flows?.[0].label, "텔레메트리");
  assert.deepEqual(shown[0].route_offset, annotations[0].route_offset);
  assert.equal(shown[0].source_handle, "bottom");
  assert.equal(shown[0].target_handle, "top");
  assert.deepEqual(shown[0].evidence, results[0].evidence);
  assert(isFlowSelected(shown[0], "physical_downlink"));
  assert.deepEqual({annotations, results}, before);
});

test("changed scenario or hidden calculation restores the annotation with its name and path", () => {
  const annotations = [design()];
  displayFlows(annotations, [computed()]);
  assert.deepEqual(displayFlows(annotations, []), annotations);
  const moved = [design({route_offset: {x: 70, y: 90}})];
  assert.deepEqual(displayFlows(moved, [computed()])[0].route_offset, moved[0].route_offset);
  const reset = [design({route_offset: undefined})];
  assert.equal(displayFlows(reset, [computed()])[0].route_offset, undefined);
});

test("legacy and unclassified RF/ISL flows join without changing their analysis status", () => {
  for (const kind of ["rf", "isl"]) {
    for (const analysis_excluded of [undefined, false, true]) {
      const outgoing = design({kind, analysis_excluded});
      if (analysis_excluded === undefined) delete outgoing.analysis_excluded;
      const incoming = {...outgoing, id: "design_uplink", source: outgoing.target, target: outgoing.source, label: "명령 업링크"};
      const annotations = [outgoing, incoming];
      const results = [computed({kind}), computed({id: "physical_uplink", kind, source: incoming.source, target: incoming.target, label: "RF 업링크", direction: "uplink"})];
      const before = structuredClone({annotations, results});
      const shown = displayFlows(annotations, results);
      assert.equal(shown.length, 2);
      assert.deepEqual(shown.map(f => f.label), ["RF 다운링크", "RF 업링크"]);
      assert.deepEqual(shown.map(f => f.design_flows?.[0]), annotations);
      assert.deepEqual(displayFlows(annotations, []), annotations);
      assert.deepEqual({annotations, results}, before);
    }
  }
});

test("reverse direction, other endpoint, generic data flow and declared links stay separate", () => {
  for (const annotation of [
    design({source: "ground_radio", target: "ttc"}), design({target: "other_radio"}),
    design({kind: "data_flow"}), design({kind: "isl"}),
    design({origin: "declared", kind: "network_access"}),
  ]) assert.equal(displayFlows([annotation], [computed()]).length, 2);
});

test("multiple matching annotations share one line but retain every label and selection", () => {
  const annotations = [design(), design({id: "science_data", label: "관측 데이터"})];
  const shown = displayFlows(annotations, [computed()]);
  assert.equal(shown.length, 1);
  assert.deepEqual(shown[0].design_flows?.map(f => f.label), ["텔레메트리", "관측 데이터"]);
  assert(isFlowSelected(shown[0], "science_data"));
  assert.deepEqual(displayFlows(annotations, []), annotations);
});

test("ISL annotations join only the matching direction, and extra calculated links remain", () => {
  const annotations = [design({kind: "isl"})];
  const results = [computed({kind: "isl", label: "ISL", direction: "isl"}),
    computed({id: "reverse_isl", kind: "isl", source: "ground_radio", target: "ttc"}),
    computed({id: "attacker_rf", source: "attacker_tx"})];
  const shown = displayFlows(annotations, results);
  assert.equal(shown.length, 3);
  assert.equal(shown[0].design_flows?.length, 1);
  assert.equal(shown[1].id, "reverse_isl");
  assert.equal(shown[2].id, "attacker_rf");
});

test("ambiguous calculated results are never collapsed or chosen by a guessed label", () => {
  const shown = displayFlows([design()], [computed(), computed({id: "other_direction", direction: "uplink"})]);
  assert.equal(shown.length, 3);
  assert(!shown.some(flow => flow.design_flows));
});

test("unmatched calculated paths and annotation paths have separate saved geometry", () => {
  const annotations = [design()];
  const metadata = {physical_downlink: {route_offset: {x: 80, y: 30}}};
  assert.deepEqual(displayFlows([], [computed()], metadata)[0].route_offset, {x: 80, y: 30});
  assert.deepEqual(displayFlows(annotations, [computed()], metadata)[0].route_offset, annotations[0].route_offset);
});
