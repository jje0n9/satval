# SatVAL

SatVAL is a Datalog-based attack graph generation and prioritization framework
for satellite-ground systems. It extends MulVAL-style rule-based reasoning with
SPARTA-based inference rules and physical feasibility verification for
space-link availability, temporal ordering, and temporal overlap.

The repository contains the SatVAL rule set, scenario preprocessing tools, an
integrated MulVAL execution pipeline, risk-informed path prioritization based
on SPARTA Notional Risk Score (NRS) values and contact-window durations, and an
auxiliary LLM-assisted rule-maintenance utility. Bundled examples can be
regenerated from source inputs, with small representative outputs included for
quick inspection.

The current browser studio uses `satval_rules_v2.P`. It lets you draw a system
DFD, choose an Entry and goal element, set attacker assumptions, and inspect
the resulting attack graph. Scenario contact checks can be ON (orbit, time,
station position, and RF inputs) or OFF (declared DFD links only). Saved v2
example projects include the C1-D through C5 studies under
`examples/projects/`.

Orbital preprocessing now uses **Orekit 13.1.9** through JPype, with Java 21
provided by the Python environment and a pinned offline Earth-orientation /
leap-second dataset. Existing TLE scenarios and sampled contact semantics are
preserved. Skyfield is retained only as a development reference for regression
comparisons. Optional [RF antenna pointing](docs/rf-pointing.md) adds nadir or
configured-target tracking with an explicit simplified gain pattern; legacy
inputs need no new fields. Operating modes, equipment schedules and eclipse
policies are deferred pending standards/mission research. ISL remains the
existing range/LOS/profile model. See [the migration plan and validation
results](docs/orekit-migration.md).

## Repository Layout

```text
SatVAL/
  SatVAL_rules.P                 # SatVAL/MulVAL rule file
  satval_rules_v2.P              # Current browser-studio rule file
  run_pipeline.py                # Integrated preprocessing -> MulVAL -> prioritization pipeline
  satval_input_generator/        # Scenario/static preprocessing
  satval_project/                # Versioned project model, DFD projection and .P/YAML adapters
  satval_web/                    # Local DFD editor API and transactional editing commands
  web/                           # React/TypeScript browser studio
  risk_assessment/               # Graph summary and path-priority report generation
  sparta_updater/                # SPARTA-based rule maintenance utilities
  paper_artifacts/               # Supplementary artifacts for the SatVAL paper
  examples/
    common/                      # Shared attacker, ground-station, and satellite YAML files
    e01_rf_replay_from_scratch/  # Example input: scenario.yaml + static.P
    e02_component_cross_sat_linked/
    projects/                    # Editable original and v2 example projects
    sample_outputs/              # Representative AttackGraph.pdf and risk_report.html files
```

## Project Model and File Conversion (Phase 1)

The first UI milestone adds a versioned project format and a Python/CLI adapter.
It imports existing `static.P` and scenario YAML (including shared files), exposes
nodes and declared flows for the DFD editor, saves layout and analysis
selection, and exports inputs accepted by the existing pipeline. The browser
editor is available in Phase 2 below. SQLite rule management is a subsequent milestone.

```powershell
.\.venv\Scripts\python.exe -m satval_project inspect examples\projects\e01.satval.json
.\.venv\Scripts\python.exe -m satval_project validate examples\projects\e01.satval.json
.\.venv\Scripts\python.exe -m satval_project export examples\projects\e01.satval.json --out-dir examples\output\project_export\e01
```

See [the project-model guide](docs/project-model.md) for import/export commands,
the Python editing API, preservation guarantees, limitations and validation.

## Browser DFD Editor (Phase 2)

Edit standard DFD and satellite-system elements, connections, trust boundaries,
security properties, Entry/Target and physical scenario settings in a local browser.
Edit `static.P` in the browser and apply it back to the DFD. Exported `.P` files
carry layout, labels, trust boundaries and flow routing in a Prolog comment, so
reimporting `.P` with inline scenario YAML restores the diagram. Unmapped design
flows must be assigned an analysis type or explicitly marked as annotations before
exporting an analysis bundle. The bundle includes a per-flow conversion report.

The two original examples now show RF/ISL edges calculated by the existing physical
engine, with contact windows and host/component-level evidence. Computed edges are
regenerated when inputs change. Their curves and labels can be dragged without
changing the computed endpoints or analysis inputs. Design RF/ISL lines do not assert
physical connectivity. Full original-versus-editor-export analysis equivalence can
be reproduced with `python -m satval_project.verify --with-mulval --through-editor`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.\.venv\Scripts\python.exe -m satval_web
```

Open <http://127.0.0.1:8765>. The frontend requires Node.js 22.12+ and pnpm 11.
After setup, `start-editor.cmd` also starts the editor on Windows. Docker is only
needed when running the analysis pipeline, not for editing.
See [the Korean browser-editor guide](docs/browser-editor.md) for the UI workflow,
file handling, limits and development commands.

## Browser Threat Analysis

After applying the DFD properties, attack goals and scenario settings, open
**위협 분석 → 분석 실행**. The server snapshots the project, static facts, scenario
and reviewed rules, then runs the existing preprocessing, MulVAL and NRS tools
as a background job. Multiple attack goals are evaluated separately. Docker
Desktop and the local `wilbercui/mulval` image must be available.

The result view provides technique/conclusion-specific threats, their actual
deriving rules and prerequisites, ranked attack paths, a dependency graph with
optional complete AND/OR evidence, and RF/ISL timing evidence. Arrows show
prerequisite-to-result dependencies, not a total temporal attack sequence.
Results concern the selected goals; an unreachable goal is distinct from an
engine failure and is not a finding of safety.

Runs can be stopped, reopened after a page reload, and downloaded with their
inputs, rule snapshot, per-goal graphs/paths and logs. Changing model semantics
or the engine marks the earlier result as belonging to different inputs;
moving diagram elements without changing semantics does not. Local run
artifacts are stored under `workspace_data/analyses/`, separate from saved
projects. The server runs one job at a time, limits proof enumeration to 5,000
per goal and applies stage timeouts. Restarting the server marks unfinished
records as interrupted.

Web execution accepts grounded declared primitive facts and declared derived
goals. Opaque Prolog directives/rules and assertions of derived states are
blocked at execution. Existing import/export preservation remains available;
explicit initial execution should use `initialExecution`.

## Requirements

- Python 3.10+
- Docker with access to a MulVAL image, default: `wilbercui/mulval`
- Graphviz `dot` for `AttackGraph.pdf` rendering
- Python dependencies listed in `requirements.txt`

Install the Python dependencies from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On Linux/macOS, activate the virtual environment in the usual way and run the
same `pip install -r requirements.txt` command.

## Quick Start

Run a bundled example end to end:

```powershell
.\.venv\Scripts\python.exe .\run_pipeline.py --example e01_rf_replay_from_scratch
.\.venv\Scripts\python.exe .\run_pipeline.py --example e02_component_cross_sat_linked
```

Each run performs:

1. SatVAL input generation from `scenario.yaml` and `static.P`
2. MulVAL attack-graph generation through Docker
3. Graph summary generation
4. Risk-informed path-priority report generation
5. Optional attack-graph PDF rendering through Graphviz

Generated outputs are written to:

```text
examples/output/<case>/
```

This directory is ignored by Git because it contains reproducible intermediate
and final runtime artifacts.

## Example Inputs and Sample Outputs

The example inputs are:

```text
examples/e01_rf_replay_from_scratch/scenario.yaml
examples/e01_rf_replay_from_scratch/static.P
examples/e02_component_cross_sat_linked/scenario.yaml
examples/e02_component_cross_sat_linked/static.P
```

The `scenario.yaml` files reference shared YAML components under
`examples/common/`, such as attacker, ground-station, and satellite
definitions.

Representative outputs are included under:

```text
examples/sample_outputs/<case>/
```

Each sample output directory contains:

- `AttackGraph.pdf`: rendered attack graph for visual inspection
- `risk_report.html`: ranked path-priority report

## Paper Artifacts

Supplementary materials for the SatVAL paper are stored under:

```text
paper_artifacts/
```

Included artifacts:

- `paper_artifacts/rq1a_ground_truth/gt.txt`: manually curated RQ1a
  ground-truth attack-chain definitions for cases `C1-D`, `C1-S`, and `C2`
  through `C5`. Each case records the source reference, SPARTA nodes, hard
  dependency edges, AND/alternative groups where applicable, goal node, and
  notes used for evaluation.
- `paper_artifacts/rq3_rule_maintenance/`: supplementary per-technique results
  for the RQ3 rule-maintenance evaluation.

## Running Custom Inputs

Use `--scenario` and `--static` instead of `--example`:

```powershell
.\.venv\Scripts\python.exe .\run_pipeline.py `
  --scenario path\to\scenario.yaml `
  --static path\to\static.P `
  --out-dir output\my_case
```

Useful options:

- `--rules`: choose a different rule file
- `--docker-image`: choose a different MulVAL Docker image
- `--skip-mulval`: run preprocessing only
- `--skip-risk`: skip path-priority analysis
- `--skip-graph-pdf`: skip Graphviz PDF rendering
- `--risk-env high|med|low`: select the NRS environment profile

## Running Modules Separately

Preprocessing only:

```powershell
.\.venv\Scripts\python.exe -m satval_input_generator `
  --scenario examples\e01_rf_replay_from_scratch\scenario.yaml `
  --static examples\e01_rf_replay_from_scratch\static.P `
  --rules SatVAL_rules.P `
  --out examples\output\e01_rf_replay_from_scratch\input.P
```

Path prioritization on an existing MulVAL graph:

```powershell
.\.venv\Scripts\python.exe -m risk_assessment `
  --mode risk-report `
  --vertices examples\output\e01_rf_replay_from_scratch\VERTICES.CSV `
  --arcs examples\output\e01_rf_replay_from_scratch\ARCS.CSV `
  --out examples\output\e01_rf_replay_from_scratch\risk_report.html
```

## Reviewed Rule Semantics and Verification

The 2026-11-05 revision uses explicit, target-scoped permissions, artifact
contents, command effects, activation conditions, and physical opportunities.
See [the update report](docs/rule-update-2026-11-05/report.html),
[input contracts](docs/rule-contracts.html), and
[the source rationale](docs/rule-audit-2026-11-05/source-rationale.html).
The two example inputs explicitly document their added assumptions; their
previous versions are preserved under `docs/rule-update-2026-11-05/example-baseline/`.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m satval_rules.verify --xsb --examples
.\.venv\Scripts\python.exe -m satval_project.verify --with-mulval --through-editor
```

The XSB and full-pipeline checks require the local `wilbercui/mulval` Docker
image. `run_pipeline.py` now selects the complete rules with MulVAL `-r`,
rather than appending MulVAL defaults that could bypass the reviewed guards.
Preprocessing derives its default dependency index from the selected rules
and writes `input_rule_contracts.json`. This is a possible missing-input
inventory across alternative goal branches, not a safety verdict or a list
of conditions that every attack must satisfy. The legacy execution model
supports one attacker per analysis; separate multiple attackers into scenarios.
Legacy IMP-0001 through IMP-0006 labels remain for NRS compatibility, so this
revision does not claim a complete migration to the latest SPARTA taxonomy.

The [489-clause exhaustive audit](docs/rule-exhaustive-2026-11-05/report.html)
is preserved as the pre-fix record. Its six findings are addressed in the
[repair and revalidation report](docs/rule-fixes-2026-11-05/report.html).
The current program has **501 clauses**: 21 modified, 4 consolidated/removed,
and 16 added, retaining 125 technique IDs. Every clause has a primitive-supported
XSB witness; all 1,515 immediate-premise omission checks block their branch.
All 3,485 producer/consumer candidates are classified, including constant and
catalog exclusions. Sixty-six targeted repair cases check blocked counterexamples
and preserved legitimate routes. Both example DFD round-trips retain their
generated facts, attack graphs, proofs, and risk under the current rules.

The changes require reachable command-capable roles, readable replay artifacts,
explicit code activation, matching exploit/service identities, and data provenance
for each exfiltration route. `rfEndpoint/2` accepts only `uplink` or `downlink`;
ISL terminals use `islEndpoint/1`. CLI and DFD import/export share this check.
No primitive was added in this repair; the existing `exfilChannelData/4` contract
now also supports the `developer` channel. New intermediate states are derived
by rules, not assertions to add to input files.

These checks cover all clauses and adjacent rule pairs, but do not enumerate
every possible system, value, or timing configuration. They are not a universal
proof of every rule's security semantics. The historical report generator is
guarded against overwriting the old evidence with the new program.

```powershell
.\.venv\Scripts\python.exe -m pytest -q --junitxml=examples/output/rule_fixes/pytest.xml
.\.venv\Scripts\python.exe -m satval_rules.verify --xsb --examples --out-dir examples/output/rule_fixes/regression
.\.venv\Scripts\python.exe -m satval_rules.exhaustive --xsb --out-dir examples/output/rule_fixes/exhaustive
.\.venv\Scripts\python.exe -m satval_rules.direct_audit --manifest examples/output/rule_fixes/exhaustive/manifest.json --out-dir examples/output/rule_fixes/direct
.\.venv\Scripts\python.exe -m satval_rules.audit_followups --manifest examples/output/rule_fixes/exhaustive/manifest.json --out-dir examples/output/rule_fixes/followups
.\.venv\Scripts\python.exe -m satval_project.verify --with-mulval --through-editor --out-dir examples/output/rule_fixes/roundtrip
.\.venv\Scripts\python.exe -m satval_rules.repair_report
```

## SPARTA Rule Updater

The updater defaults to `satval_rules_v2.P`. Its offline context check compares
the chain and description sheets to the selected rules. For a v2 source it
also checks predicate names and arities in the clauses, then compares the
saved JSON index entries and source digest to the source when the index exists.
Add `--technique ID` to see how many existing rule summaries cover that ID.
The Pass 2 count is the number of declared derived names without a producer.

```powershell
.\.venv\Scripts\python.exe -m sparta_updater --check-context
```

The packaged v2 workbook is `sparta_updater/satval_rules_v2.context.xlsx`.
After editing a rules file, use `--refresh-context` with the same `--rules`
selection to rebuild both artifacts offline. `--rules SatVAL_rules.P`
selects the legacy workbook and index. Local research runs are excluded from
the repository.
The updater checks v2 signatures during draft validation and again before
writing the reviewed clauses and declarations.

To compare the selected rules with the live SPARTA catalog, run

```powershell
.\.venv\Scripts\python.exe -m sparta_updater --diff-only
```

Diff-only runs do not require an LLM backend. Rule generation supports local
Ollama and Claude backends; use `--backend` and `--model` to select a backend
and model. Claude support requires the optional `anthropic` package and an
Anthropic API key. Applying generated rules should be reviewed carefully before
committing.

### SPARTA Description 변경 추적과 근거 검토

`--diff-only`는 원문 판본, 공식 URL, Description 전문, 문장별 추가·교체·삭제, 같은 TECH ID의 기존 rule ID를 JSON에 기록한다.
기본 비교 대상은 해당 규칙 파일에서 마지막으로 읽기에 성공한 설명이다. 처음 본 원문과 공식 신규 공지는 구분한다.
누락된 페이지를 폐기로 처리하지 않는다. 조회 이력과 실제 추가된 rule ID 이력은 별도로 저장한다.
기본 출력 위치는 `workspace_data/sparta_updater/<규칙 파일명>/`이며 실행마다 별도 JSON을 만든다.

```powershell
.\.venv\Scripts\python.exe -m sparta_updater --diff-only --technique IA-0013
.\.venv\Scripts\python.exe -m sparta_updater --source-review --from-diff "1단계에서 출력된 JSON 경로" --backend ollama
```

`--from-diff`는 1단계에서 읽은 두 판본과 규칙 파일 해시를 그대로 사용한다. `--technique`를 추가하면 해당 TECH만 검토한다.
`--source-bundle`과 `--previous-bundle`에 각각 현재·이전 SPARTA STIX 번들을 주면 보관된 판본을 오프라인으로 비교할 수 있다.
두 번들을 지정한 전체 검토는 설명이 바뀐 항목과 추가된 항목을 대상으로 한다. 동일한 항목도 ID를 지정하면 검토할 수 있다.

카드는 `techniques[TECH].evidence_review.cards`에 있다. `V2-xxxx.P1`은 첫 번째 전제, `V2-xxxx.H`는 결론,
`source.N`은 기존 절과 독립적으로 원문에서 읽은 주장이다. 출처별 인용, 적용 범위, 필수·조건부·예시 구분, 등급과 이유가 남는다.
전제 간 AND·OR에는 별도 인용이 필요하다. `associated_rule_ids`는 같은 TECH의 검토 대상이며,
`affected_draft_cards`는 같은 규칙 판본의 과거 카드가 이번에 바뀐 문장을 실제로 인용한 경우다.
`unresolved`는 근거 부족이라는 검토 결과다. `incomplete`는 카드 누락, 잘못된 인용, 모델 응답 오류 등으로 검토 자체가 미완료인 경우다.
이 경우 CLI는 JSON을 저장하고 종료 코드 2를 반환한다. 인용 일치는 자동 검사하고, 인용이 주장의 의미까지 지지하는지는 사람이 확인한다.

`--review-assumptions`는 사례 가정 ID와 원문 문자열을 담은 JSON을 받는다.
`--evidence-input`은 작성해 둔 카드를 LLM 호출 없이 검증한다.
`sparta_updater/examples/v31_evidence_review.json`에는 보관된 v3.1에 대한 IA-0013과 DE-0012 예시가 있다.
`--source-review`는 근거 보고서를 작성하고 종료한다.

## Notes

- `examples/output/` is intentionally ignored by Git.
- `examples/sample_outputs/` is intentionally tracked because it contains small
  representative PDF/HTML outputs.
- `AttackGraph.pdf` generation requires Graphviz. If `dot` is unavailable, the
  rest of the pipeline can still run.
