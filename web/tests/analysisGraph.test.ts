import { test } from "node:test";
import assert from "node:assert/strict";
import { entryEvidenceNodes, goalEvidence, proofDisplayGraph } from "../src/analysisGraph.ts";

test("attacker link into selected RF entry is a start, mission link alone is not", () => {
  const nodes = [
    {id:1,type:"LEAF",label:"",predicate:"link",arguments:["attacker_tx","comms","up","rf_frame"],sources:["attacker_off_assumption"]},
    {id:2,type:"LEAF",label:"",predicate:"link",arguments:["ground_tx","comms","up","rf_frame"],sources:["dfd_only_link"]},
    {id:3,type:"LEAF",label:"",predicate:"link",arguments:["attacker_tx","other","up","rf_frame"],sources:["attacker_off_assumption"]},
  ];
  assert.deepEqual(entryEvidenceNodes(nodes, "comms"), [1]);
});

test("supplier access to the selected software module is a start", () => {
  const nodes = [
    {id:1,type:"LEAF",label:"",predicate:"supplierAccess",arguments:["insider","vendor","trigger"],sources:["settings.attacker.supplier_accesses"]},
    {id:2,type:"LEAF",label:"",predicate:"supplierAccess",arguments:["insider","vendor","action"],sources:["settings.attacker.supplier_accesses"]},
  ];
  assert.deepEqual(entryEvidenceNodes(nodes, "trigger"), [1]);
});
import { indexDfdEvidence } from "../src/v2/proofDfd.ts";

test("DFD evidence uses exact flow IDs for a computed route and ignores matching classification names", () => {
  const flows = [
    {id:"out", source:"a", target:"b"}, {id:"next", source:"b", target:"c"},
    {id:"reverse", source:"b", target:"a"}, {id:"parallel", source:"a", target:"b"},
  ];
  const refs = indexDfdEvidence([
    {id:7, kind:"LEAF", label:"", predicate:"link", arguments:["a","c","route_xyz","ground_network"],
      route_nodes:["a","b","c"], route_flows:["out","next"]},
    {id:8, kind:"LEAF", label:"", predicate:"carries", arguments:["out","reverse"]},
  ], new Set(["a","b","c"]), flows);
  assert.deepEqual(refs.get("out"), [7,8]);
  assert.deepEqual(refs.get("next"), [7]);
  assert.deepEqual(refs.get("b"), [7,8]);
  assert.equal(refs.has("parallel"), false);
  assert.equal(refs.has("reverse"), false);
});

test("AND prerequisites remain separate branches toward the result", () => {
  const nodes = [
    { id: 1, type: "OR", label: "goal" },
    { id: 2, type: "AND", label: "rule" },
    { id: 3, type: "OR", label: "a" },
    { id: 4, type: "OR", label: "b" },
  ];
  const edges = [
    { from: 1, to: 2 },
    { from: 2, to: 3 },
    { from: 2, to: 4 },
  ];
  const graph = proofDisplayGraph(nodes, edges, [1, 3, 4]);
  assert.deepEqual(graph.edges, [
    { source: 3, target: 1 },
    { source: 4, target: 1 },
  ]);
  assert.equal(
    graph.nodes.find((n) => n.id === 3)!.position.x,
    graph.nodes.find((n) => n.id === 4)!.position.x,
  );
  assert(
    graph.nodes.find((n) => n.id === 1)!.position.x >
      graph.nodes.find((n) => n.id === 3)!.position.x,
  );
});

test("highlight only recorded dependencies between the selected entry and selected goal", () => {
  const nodes = [1,2,3,4,5,6,7].map((id) => ({id, type: "OR", label: String(id)}));
  const edges = [[1,2],[2,3],[2,4],[1,5],[5,4],[6,3],[6,7]].map(([from,to]) => ({from,to}));
  const view = goalEvidence(nodes, edges, 1, [3]);
  assert.deepEqual([...view.fromEntry].sort(), [1,2,3]);
  assert.deepEqual(view.nodes.map((n) => n.id), [1,2,3,4,5]);
  assert.equal(view.edges.length, 5);
  assert.equal(goalEvidence(nodes, edges, 1, [7]).fromEntry.size, 0);
  assert.equal(goalEvidence(nodes, edges, 1, []).fromEntry.size, 0);
});
test("full proof retains rule nodes and dangling graph roots are ignored", () => {
  const nodes = [
    { id: 1, type: "OR", label: "goal" },
    { id: 2, type: "AND", label: "rule" },
    { id: 3, type: "LEAF", label: "input" },
  ];
  const graph = proofDisplayGraph(nodes, [
    { from: 0, to: 1 },
    { from: 1, to: 2 },
    { from: 2, to: 3 },
  ]);
  assert.deepEqual(graph.edges, [
    { source: 2, target: 1 },
    { source: 3, target: 2 },
  ]);
  assert.equal(graph.nodes.length, 3);
});
