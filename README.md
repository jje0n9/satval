# SatVAL

## 1. Overview

SatVAL is a local web tool for exploring attack paths in satellite and ground systems. You model the system as a **data flow diagram (DFD)**, enter an operational scenario and the attacker's initial resources, and select an impact goal. SatVAL generates `static.P` from those inputs and calculates an attack graph with SPARTA-based MulVAL rules. A project can contain multiple satellites and ground stations.

**Workflow:** Define the system, goal, and Contact calculation ON/OFF setting in **System DFD** → enter time, orbit, and RF conditions in **Scenario** when ON → set initial resources in **Attacker assumptions** → calculate and inspect the **Attack graph**.

The image below shows the result for the included OPS-SAT example. A path in the graph is a conclusion **derived from the model and assumptions you entered**.

![Attack graph for the OPS-SAT example](assets/screenshots/05-attack-graph.png)

## 2. Install and run

On Windows, you need Python 3.10 or later, Node.js 22.12 or later, and Docker Desktop. Run these commands in PowerShell, in order:

```powershell
git clone https://github.com/jje0n9/satval.git
cd satval
docker pull wilbercui/mulval
npm install -g pnpm@11
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
cd web
pnpm install --frozen-lockfile
pnpm build
cd ..
.\.venv\Scripts\python.exe -m satval_web
```

Open <http://127.0.0.1:8765> in your browser. Docker Desktop must be running before you calculate an attack graph. After the first installation, you can restart the server with `start-editor.cmd` in the repository root.

> Want to explore a completed project first? Go to [4. Example project (OPS-SAT)](#4-example-project-ops-sat).

## 3. Create a new project

### 3.1. Start with a blank project

Choose **Open → New blank project** at the top right. The DFD is empty, and **Contact calculation is ON** by default. One ground station and one satellite are enough for a first model.

![Blank DFD in a new project](assets/screenshots/07-blank-project.png)

### 3.2. Draw the System DFD

1. Use **+ Satellite** and **+ Ground station** above the canvas to add an area for each asset. Rename the areas to match your system.
2. Drag components from **Stencils** on the right into those areas, or double-click a stencil to place it. For the example below, add a **Ground Segment Transmission and Reception Module Process** to the ground station, and a **Satellite communications module** and **Command and Data Handling** component to the satellite. Their display names have been changed to **Ground radio**, **SATCOM**, and **C&DH**; renaming does not change their stencil types.
3. Draw arrows between the components' connection points. Select each arrow, then set its **Flow type** and **Carried data** in **Properties**. In the example, Ground radio → SATCOM is *Uplink / command*, SATCOM → Ground radio is *Downlink / telemetry*, and SATCOM → C&DH is an internal *command* flow.
4. Select the ground radio and set **[satellite name] Mission role** for the satellite it serves. This relationship is needed when ON calculates a ground-station-to-satellite link.
5. Check the satellite's initial mode. A new satellite starts in **Operational**. Change it to **Pre-launch** or **Safe** if that fits your model.
6. Select **Confirm DFD and select scope** at the bottom. Choose the **Attack entry element** (where the attacker attempts to enter), **Target element** (the element whose impact you want to examine), and **Final goal** (an IMP technique). Selecting an entry does not, by itself, grant the attacker access.

![Beginner satellite and ground-station DFD with component properties](assets/screenshots/02-system-dfd.png)

The **Contact calculation** switch is above the DFD canvas. **ON** calculates satellite links from time, orbit, location, and RF conditions. **OFF** uses the drawn mission links as scenario assumptions; it does not verify physical contact. If orbit or RF information is unavailable, OFF lets you explore a logical attack path first. Do not treat invented orbit or RF values as physical validation.

### 3.3. Enter the Scenario

Select **Scenario** on the left. The **Scope from DFD** panel shows the Entry, Target, and Final goal selected in the DFD. Use **Change in DFD** if you need to change them.

**With Contact calculation OFF:** The time, orbit, and RF fields are locked. You can calculate a graph using the mission links drawn in the DFD and your attacker assumptions. This does not establish that physical contact occurred or that a command was received.

**With Contact calculation ON:** Work through the three screens below. The numbers and TLE in these screenshots are **fictional values used to show where inputs belong**. They are not OPS-SAT data or values to copy into another satellite model.

**Step 1 — Time, location, and orbit:** Enter the UTC analysis period and the location information for the satellites and ground stations involved in the links.

![ON scenario: analysis period, TLE, and ground-station position](assets/screenshots/08-scenario-on-time-orbit.png)

<details>
<summary>Time, orbit, and ground-station fields</summary>

| Field | Meaning and unit | When to enter it |
| --- | --- | --- |
| Start / End · UTC | The period during which SatVAL checks for contact. End must be later than Start. | Required for ON analysis. Enter **UTC** even if your browser displays AM/PM. |
| Orbit sample interval (seconds) | How often the orbit and contact are sampled. | A new project defaults to **60 seconds**; start with that value. A shorter interval can capture brief contacts in more detail but increases computation. |
| Satellite initial mode | The satellite's Pre-launch, Operational, or Safe state at the start of the analysis. | Choose it for each satellite. Operational is the default for a new satellite. |
| TLE Line 1 / Line 2 | A Two-Line Element set: two lines describing the satellite's orbit. | **Both lines** are needed to calculate that satellite's links in ON mode. SatVAL does not generate a TLE. |
| Latitude / Longitude (°) | The ground station's position. Latitude runs from −90° to 90°; longitude runs from −180° to 180°. | Both values are needed to calculate a link involving that ground station in ON mode. |
| Altitude (m) | The ground station's elevation above sea level. | Optional. A blank value is treated as **0 m**. |
| Served satellite / Operation start and end | A separate period during which the ground station serves a particular satellite. | Use only if such a period applies. Otherwise, SatVAL uses the DFD **Mission role** and the full analysis period. If you set a separate period, provide the satellite and both times together. |

</details>

**Step 2 — Per-link communications:** Only uplinks, downlinks, and crosslinks drawn in the DFD appear here. Expand an uplink or downlink to enter the connected transmitter and receiver's RF values. On an **uplink**, the ground station transmits and the satellite receives; a **downlink** is the reverse. A crosslink shows a **Crosslink profile** for each satellite and **Common crosslink settings**.

![ON scenario: uplink frequency and transmitter/receiver fields](assets/screenshots/09-scenario-on-rf.png)

<details>
<summary>Link and RF fields</summary>

| Field | Meaning and unit | How it is used for contact calculation |
| --- | --- | --- |
| Center frequency (Hz) | The link's center frequency. For example, 2.05 GHz is **2050000000 Hz**. | Required for the RF link calculation. Changing this field sets the same frequency on both connected assets. |
| Transmit power (W) | The transmitter's output power. | A positive value is needed on the transmitter. |
| Transmitter / receiver antenna gain (dBi) | The gain of each antenna. | Enter a value at both ends. |
| Receiver bandwidth (Hz) | The bandwidth processed by the receiver. | A positive value is needed on the receiver. |
| Noise figure (dB) / Required SNR (dB) | Receiver noise and the signal-to-noise threshold. | Enter both on the receiver. |
| Transmitter bandwidth (Hz) | The transmitted signal's bandwidth. | Enter it if you have the equipment specification. The current basic RF readiness check requires the **receiver** bandwidth. |
| Modulation / Waveform | Information used to check whether the two devices are compatible. | **Optional.** If both ends are blank, compatibility is assumed rather than checked. |
| Common crosslink settings | The maximum satellite-to-satellite range (km), Earth line-of-sight check, and related settings. | Shown only if the DFD contains a crosslink. A blank maximum range uses the calculator's **5000 km** default; the Earth line-of-sight check is on by default. |
| Optical medium | A flow marked as optical in the DFD. | Optical pointing is not calculated at present, so this flow is excluded from ON contact verification. |

</details>

**Step 3 — Review inputs:** Check the readiness of the **Analysis period**, each satellite's **orbit**, each ground station's **location**, and each link's **Mission role** and **RF** values. If a Mission role is missing, return to the ground radio's properties in **System DFD**.

![ON scenario: input readiness review](assets/screenshots/10-scenario-on-review.png)

**“Calculation inputs ready” means the required values have been entered; it does not mean contact occurred.** Select **Contact calculation** on this screen to inspect the calculated contacts, or run the full analysis with **Attack graph → Calculate graph**. You can navigate between screens with missing values, but an incomplete satellite link may remain unverified and cannot be derived. ON calculates **mission satellite links**; it does not automatically calculate physical RF contact for an attacker's device.

### 3.4. Set Attacker assumptions

On the **Attacker assumptions** screen, place resources the attacker already has at the start of the scenario under **Initially held or controlled**. Put resources the attacker may acquire later under **Available to acquire**. Choose **Type of resource to add → Add**, then set the resource's target in the properties panel.

![Attacker resources and target selection](assets/screenshots/04-attacker-assumptions.png)

For a credential, check **Target service** and **Credential scope** (for example, login, read, or write). For RF equipment, check the **Target data flow** and equipment band. SatVAL does not assume that a selected resource works against every element. In **OFF** mode, set the device's **Frame-contact assumption** if you want to assume it can send or receive a frame on a particular flow. This is an analysis assumption, not a calculated contact.

### 3.5. Inspect the analysis result

Select **Attack graph → Calculate graph** on the left. **Logic graph** shows how input facts, helper rules, and SPARTA techniques connect to the goal. AND means every prerequisite is needed; OR represents alternative ways to derive a result. Select a node to inspect the prerequisites used for its conclusion.

**DFD path** highlights the elements and flows used in the proof. **Path priority** ranks the derived paths.

![DFD flows used in an attack proof](assets/screenshots/06-dfd-path.png)

**Download static.P** exports the rule engine input generated from the current model. **Goal not reached** means the selected goal was not derived from the current model, assumptions, and rules. It is not a finding that the real system is safe.

### 3.6. Save and reopen a project

**Save** at the top right stores the project in the current browser. **Export** downloads an editable project JSON file; on another machine, open it with **Open → Open project JSON file**. `static.P` is generated for calculation, so export the JSON if you want to preserve an editable project.

## 4. Example project (OPS-SAT)

### 4.1. Case and modeling scope

The included public example is a **logical DFD** based on [ESA's account of an OPS-SAT in-orbit security demonstration](https://www.esa.int/Enabling_Support/Operations/ESA_oversees_in-orbit_cybersecurity_demonstration) and the [demonstration slides](https://9332937.fs1.hubspotusercontent-na1.net/hubfs/9332937/Hack%20CYSAT%20Thal%C3%A8s.pdf?_hsmi=258058261). It is not an equipment wiring diagram and does not reconstruct every contact time. The public material does not provide the precise times and ground-station positions needed here, so **Contact calculation is OFF**.

### 4.2. Open and inspect the example

Choose **Open → Example project → OPS-SAT security demonstration**. The editable project file is [`examples/projects/c3-opsat-evidence.satval-v2.json`](examples/projects/c3-opsat-evidence.satval-v2.json).

![Selecting the OPS-SAT example from the Open menu](assets/screenshots/01-open-example.png)

In **System DFD**, you can inspect the ground test software, the OPS-SAT onboard test and processing components, and their data flows. The **Scenario** selects **ground application** as Entry, **OPS-SAT** as Target, and **IMP-0010 Data manipulation** as the Final goal. **Attacker assumptions** includes a credential for test-payload access and a prepared exploit tool as initial resources.

### 4.3. Interpret the result

Run **Attack graph → Calculate graph** to see the rule path to the selected goal, as in the result image near the top of this guide. **DFD path** shows the flows used in that proof. The example's links are **DFD assumptions** in OFF mode: reaching the goal in the graph is not evidence that RF contact occurred at a particular time.

<details>
<summary>Frequently asked questions</summary>

| Question | Answer |
| --- | --- |
| Can I start without a satellite TLE or RF specifications? | Yes. Use **Contact calculation OFF** to analyze logical paths from the DFD and attacker assumptions. Do not interpret the result as physical contact validation. |
| Does an ON scenario with all inputs marked ready mean an attack is possible? | No. Readiness only means the inputs are present. Check the calculated contacts and attack graph separately. |
| What does Goal not reached mean? | The goal was not derived from **the current inputs and rules**. Check the DFD flow direction and carried data, Entry and Target, initial resources, and ON contact results. |
| What if a Docker error appears? | Check that Docker Desktop is running and the `wilbercui/mulval` image is installed. |
| What is the difference between Save and Export? | Save stores the project in this browser. Export downloads a JSON file you can open elsewhere. |

</details>
