# Optional RF antenna pointing

This is a communication-only extension following the Orekit engine replacement.
It does not implement operating modes, equipment schedules or eclipse policies.
The review mentions pointing and operating modes; it does not explicitly request
eclipse-dependent operation. The latter two work items are deferred by the user.

## User input

Select a satellite, ground station or attacker region → physical settings →
optional RF antenna pointing. Existing scenarios need **zero new fields**.
With no antenna setting, legacy gains and the attacker-to-GS fixed sidelobe loss
remain unchanged. This is labelled **pointing not assessed**, not omnidirectional.

- Satellite: select **Nadir** or **track a selected asset**.
- Ground station / attacker: select **track a selected asset**.
- Target tracking needs one choice from existing physical assets, not new TLEs
  or coordinates. The same target is tracked throughout the analysis; the
  legitimate antenna never turns automatically toward the attacker being tested.
- Optional advanced fields: full half-power beam width and maximum attenuation.
  The visible initial values (30 degrees, 30 dB) are **illustrative assumptions**,
  not mission specifications. They must be justified or varied for publication.
  Missing real antenna data cannot be recovered from a TLE.

## Model and limits

Orekit supplies positions, frame transformations and `NadirPointing` attitude.
Nadir uses the spacecraft +Z antenna axis pointing at the ellipsoid subpoint.
Tracking uses the configured target's instantaneous position in GCRF, with ideal
steering and no slew-rate, gimbal, calibration or acquisition constraints.

SatVAL (not Orekit) applies the normalized, axisymmetric assumed pattern:

`loss_dB = min(12 * (off_axis_degrees / full_HPBW_degrees)^2, max_loss_dB)`

At half of full HPBW attenuation is 3 dB. TX and RX losses are subtracted from
the existing link budget, preserving the 3 dB required link margin. Outside the
main beam, power remains finite: no binary FOV cutoff. The cap is a simple
off-axis floor; it does not model measured sidelobe peaks or backlobes. This is
an analysis assumption, not an ECSS/NASA/ITU-certified equipment pattern.

One common pointing law and normalized pattern applies to all RF radios on a
host; each radio's existing peak gain is retained. This matches the existing
host-level RF model, which projects links to DFD terminals. Independent terminal
antennas, mounting rotations and measured patterns require a later model
extension. ISL still uses range/Earth LOS/profile checks, with no directional
ISL antenna or optical acquisition model. RF between rogue and target satellites
does use TX/RX pointing. Do not describe this as full spacecraft feasibility.

If a GS has directional reception enabled, computed RX loss **replaces** the
legacy fixed attacker-to-GS sidelobe loss (no double counting). Other ground
propagation assumptions remain unchanged, including surface distance, optional
visibility gate and absence of terrain/ground-horizon obstruction modeling.
Thus this change does not validate long-distance terrestrial attack links.

Missing/self/deleted target references and invalid pattern values produce input
errors. A direction vector of zero length is an error, not a feasible contact.
Unconfigured hosts remain unassessed even if their peer has pointing enabled.
Any modes/eclipse fields preserved as unknown metadata have no effect on RF.

## Storage and evidence

Pointing is stored in `scenario.yaml`, never as a fixed RF fact in `static.P`:

```yaml
rf:
  antenna:
    mode: target       # none (legacy), nadir (satellite only), target
    target_id: sat_main
    beamwidth_deg: 30
    max_loss_db: 30
```

Project JSON and the existing static.P + scenario.yaml exchange retain these
fields. `static.P` alone does not carry physical scenario settings. The DFD and
analysis results include a collapsible RF pointing summary. Time reports and
downloadable runs include `rf_pointing`: resolved per-host assumptions, evaluated
RF sample counts, TX/RX angle ranges, attenuation/margin ranges and samples that
fall below 3 dB only after adding directional loss. Samples are not attack paths.
The existing sample interval is unchanged; this is not event-resolved AOS/LOS.

For the RF link availability weight in risk scoring, each positive sample represents a time interval
centered on the sample, extending half a step on each side and clipped to
the analysis period. Overlapping intervals are counted once. The contact
report still shows the first and last positive timestamps, which coincide
when a window contains one sample. The resulting time weight is an estimate.
In the [paired rerun](rf-pointing-on-off-comparison.json), the satellite-to-external
downlink fell from three interior samples to one. Its estimated share of
the 12-hour period fell from 2.083% to 0.694%. Four of the six representative
proofs received one third of their pointing-off risk score. Two retained
their score.

## Validation (2026-11-12)

- Existing 173 Python tests and 23 new pointing tests passed; frontend 16 tests
  and production build passed. New tests cover Orekit nadir versus an independently
  constructed ellipsoid subpoint, GCRF ground/range consistency, fixed tracking
  targets, TX+RX loss, finite off-axis reception, malformed configuration, rogue
  RF branch wiring, legacy GS loss replacement and scenario round trips.
- Full MulVAL reruns of all three original examples match the saved Orekit
  baseline: generated facts, contact/time evidence, labeled graphs, selected
  AND/OR proofs and risk scores. Representative path counts remain **6 / 3 / 6**.
- An explicitly hypothetical tracking example blocks 2 of 3 eligible satellite→
  attacker RF samples and preserves all 9 eligible GS↔satellite samples. A surviving
  opportunity still supports the goal: its 6 attack paths remain. Reducing contact
  samples does not guarantee fewer attack paths and is not itself validation.
- Export/reimport of that configured example preserves settings, time evidence,
  complete graph, selected proofs and risk. See `rf-pointing-validation.json`.
- Isolated-browser checks cover optional fields, target choices, invalid widths,
  persistence, reset and actual web analysis: **15 threats / 6 paths**, with RF
  pointing evidence in the results. No JavaScript page errors. The isolated
  browser's example settings do not modify the user's saved projects.

Re-run with `python -m tests.verify_rf_pointing` (Docker required; immutable
timestamped output under `examples/output/rf_pointing`). For UI verification,
start the local server and run `node web/tests/pointing.browser.cjs`, with
`SATVAL_PLAYWRIGHT_MODULE` pointing to an installed Playwright module if needed.

## Primary references

- [Orekit attitudes](https://test.orekit.org/site-orekit-latest/architecture/attitudes.html):
  NadirPointing and explicit attitude laws; a TLE is not a mission attitude plan.
- [NASA ground data systems](https://www.nasa.gov/smallsat-institute/sst-soa/ground-data-systems-and-mission-operations/):
  directional gain, main beams and sidelobes. This motivates including direction
  in link analysis; it does not supply SatVAL's illustrative pattern parameters.
