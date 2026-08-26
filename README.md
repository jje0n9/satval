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

## Repository Layout

```text
SatVAL/
  SatVAL_rules.P                 # SatVAL/MulVAL rule file
  run_pipeline.py                # Integrated preprocessing -> MulVAL -> prioritization pipeline
  satval_input_generator/        # Scenario/static preprocessing
  risk_assessment/               # Graph summary and path-priority report generation
  sparta_updater/                # SPARTA-based rule maintenance utilities
  paper_artifacts/               # Supplementary artifacts for the SatVAL paper
  examples/
    common/                      # Shared attacker, ground-station, and satellite YAML files
    e01_rf_replay_from_scratch/  # Example input: scenario.yaml + static.P
    e02_component_cross_sat_linked/
    sample_outputs/              # Representative AttackGraph.pdf and risk_report.html files
```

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

## SPARTA Rule Updater

The `sparta_updater/` package supports SPARTA coverage checks and rule
maintenance. The safest first command is a diff-only run:

```powershell
.\.venv\Scripts\python.exe -m sparta_updater --diff-only
```

Diff-only runs do not require an LLM backend. Rule generation supports local
Ollama and Claude backends; use `--backend` and `--model` to select a backend
and model. Claude support requires the optional `anthropic` package and an
Anthropic API key. Applying generated rules should be reviewed carefully before
committing.

## Notes

- `examples/output/` is intentionally ignored by Git.
- `examples/sample_outputs/` is intentionally tracked because it contains small
  representative PDF/HTML outputs.
- `AttackGraph.pdf` generation requires Graphviz. If `dot` is unavailable, the
  rest of the pipeline can still run.
