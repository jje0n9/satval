# SatVAL

SatVAL is a local threat-modeling tool for satellite–ground systems. You draw a
data-flow diagram (DFD), describe the operating scenario and attacker starting
resources, then generate `static.P` and a MulVAL attack graph using
[SPARTA](https://sparta.aerospace.org/) based rules. The graph shows which
prerequisites and techniques support the selected impact goal. SatVAL can also
rank derived paths using SPARTA Notional Risk Scores and communication time.

The model can contain multiple satellites, ground stations, user segments, and
suppliers. A DFD flow records the intended system connection. With **Contact
calculation ON**, SatVAL additionally checks the analysis time, satellite
orbits, ground-station locations, and RF inputs before using a space link.
With **Contact calculation OFF**, it uses the DFD's declared mission links
without claiming that a real contact was physically verified.

## Start the web tool

Requirements: Python 3.10+, Node.js 22.12+, pnpm 11, and Docker Desktop with
the `wilbercui/mulval` image for attack-graph calculation. The Python
requirements install the Orekit runtime and its bundled data for orbital
preprocessing. Graphviz is optional for PDF graph export.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.\.venv\Scripts\python.exe -m satval_web
```

Open <http://127.0.0.1:8765>. After the first setup on Windows, you can also
start the server with `start-editor.cmd`.

## What to enter on each screen

### 1. System DFD

Add an asset area for each satellite, ground station, supplier, or user segment.
Drag a stencil from the right-hand palette into an asset area, or double-click
the stencil to place it. Select an element to edit its name and properties.
Connect elements with data flows. The flow's direction and carried data should
match the system you are modeling.

For example, draw **Ground station A** with a ground transceiver and
**Satellite A** with a communications module and C&DH module:

```text
Ground transceiver --[Uplink; command]--> Satellite communications
Satellite communications --[Internal bus; command]--> C&DH
Satellite communications --[Downlink; telemetry]--> Ground transceiver
```

Select **Ground transceiver** as the attack Entry, **C&DH** as the target
element, and an applicable SPARTA impact as the final goal. Entry identifies
where the attack path begins; it does not by itself grant the attacker access.
Set the satellite's initial mode on the satellite asset, for example
`Operational` or `Safe`. Element properties such as functions, flow
protection, and stored data are chosen only where they apply.

Use the **Contact calculation** switch on this screen. ON verifies the
scenario's space-link inputs; OFF uses the drawn mission-link lines and locks
the contact-input fields on the Scenario screen.

### 2. Scenario

The chosen Entry, target element, and final goal carry over from the DFD.
With Contact calculation ON, enter:

1. **Time, location, and orbit:** analysis start/end in UTC; two TLE lines for
   each satellite; latitude and longitude for each ground station. The sample
   interval starts at 60 seconds and can be changed in Advanced settings.
2. **Per-link communications:** configure only the uplinks, downlinks, and
   crosslinks drawn in the DFD. For an RF flow, enter the center frequency,
   transmitter power and antenna gain, and receiver gain, noise figure, and
   required SNR. Modulation and waveform checks are optional advanced inputs.
3. **Review inputs:** inspect missing values, then calculate contacts.

Use the bundled **Operational orbit example** to see a complete ON-mode
scenario with working TLE, station, time, and RF inputs. For a case without
reliable orbit or station data, switch Contact calculation OFF in System DFD
and keep the DFD links as explicit modeling assumptions.

### 3. Attacker assumptions

Add only resources the attacker has at the beginning of the scenario, or
separately mark resources available for later acquisition. Available resource
types include RF receivers and transmitters, jammers, exploit tools,
credentials, service rights, supplier access, and controlled space assets.
Select the DFD service, flow, asset, or permission scope that each resource
actually applies to.

For example, a ground-service login credential needs a target service and
`login` scope. An RF transmitter needs its target uplink. In OFF mode, an
assumed RF frame contact is a separate explicit assumption; selecting an RF
device alone does not establish contact.

### 4. Attack graph

Choose **Calculate graph** after completing the preceding screens. SatVAL
generates the facts in `static.P`, runs MulVAL with
`satval_rules_v2.P`, and displays:

- **Logic graph:** the selected goal, SPARTA techniques, helper rules, and
  prerequisite facts. AND requires all incoming prerequisites; OR represents
  alternative derivations.
- **DFD path:** the model elements and flows referenced by the proof.
- **Path priority:** a comparison of derived paths when scoring inputs exist.

The result screen also shows calculated mission contacts and lets you download
the generated `static.P`. A goal that is not reached means the current
inputs and rules did not derive it; it is not a general safety verdict.

## Example projects

Open examples from **Open → Built-in examples** or **Open → Case projects**.
The editable source files are in [`examples/projects`](examples/projects/).

| Project | What it demonstrates |
| --- | --- |
| Pre-launch example | A ground test environment, test records, and a supplier |
| Operational orbit example | A satellite and ground station with ON-mode contact inputs |
| C1-D · KA-SAT modem | Ground management access and subscriber-modem disruption |
| C1-S · KA-SAT service | Customer-segment requests and service flooding |
| C2 · Command replay | A satellite command path and replay assumptions |
| C3 · OPS-SAT | A hosted experiment and onboard software path |
| C4 · Maritime GPS spoofing | A vessel, satellite links, and a separate GPS receiver |
| C5 · SpyChain | Supply-chain access and onboard telemetry flow |

These projects illustrate modeling choices for the cited cases. Some use
explicit assumptions where public sources do not provide full orbit, timing,
or device details.

**Save** stores the working project in this browser. **Export** downloads a
project JSON file for backup or exchange. **Open → Project JSON file** loads
that file on another machine. The JSON project preserves the DFD, scenario,
attacker assumptions, and goal; `static.P` is the generated rule-engine input,
not a substitute for the editable project.

## Repository components

| Path | Purpose |
| --- | --- |
| [`satval_rules_v2.P`](satval_rules_v2.P) | SPARTA-based MulVAL rules used by the current web studio |
| [`web/`](web/) and [`satval_web/`](satval_web/) | Browser interface and local API |
| [`satval_project/`](satval_project/) | Project model, validation, and import/export |
| [`satval_input_generator/`](satval_input_generator/) | `static.P`, scenario, orbit, and link preprocessing |
| [`risk_assessment/`](risk_assessment/) | Path scoring and reports |
| [`sparta_updater/`](sparta_updater/) | Rule-maintenance workflow |
| [`SatVAL_rules.P`](SatVAL_rules.P) | Earlier rule set used by the original pipeline examples |

The original command-line pipeline remains available:

```powershell
.\.venv\Scripts\python.exe .\run_pipeline.py --example e01_rf_replay_from_scratch
.\.venv\Scripts\python.exe .\run_pipeline.py --example e02_component_cross_sat_linked
```

See the [browser guide](docs/browser-editor.md),
[project-model guide](docs/project-model.md), and
[orbit migration notes](docs/orekit-migration.md) for implementation details.
