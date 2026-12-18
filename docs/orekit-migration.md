# Orekit migration and communication feasibility plan

Updated 2026-11-12. Mitigation integration is out of scope. English UI conversion
remains the final product step. This plan separates completed work from planned
capabilities; installing Orekit alone does not implement pointing or operations.

## Scope correction (2026-11-12)

The reviewer explicitly names **antenna pointing, spacecraft operational modes,
and other mission constraints** as factors not yet considered. This is not a
requirement to implement three specific features. Eclipse-dependent policies
were our proposed extension, not an explicit request in the review.

The user now prioritizes communication: Orekit migration (complete) and optional
RF antenna pointing. Operational modes, equipment on/off schedules and
eclipse-dependent policies are **deferred**, pending ECSS/NASA and mission-specific
research. They are not required inputs and are not presented as implemented.
CCSDS file support remains a separate planned import/export improvement.

The first communication extension is documented in [rf-pointing.md](rf-pointing.md).
It reuses existing TLEs, ground locations and radio gains, with opt-in nadir or
fixed-target tracking and an explicit simplified antenna pattern. Existing
scenarios require no new fields. Missing pointing is reported as unassessed.

## Stages and acceptance criteria

1. **Replace Skyfield with Orekit (completed 2026-11-12).** Preserve TLE inputs, sampled
   contact semantics, RF constraints, rule semantics, and the current spherical
   Earth ISL obstruction test. Use explicit inertial/terrestrial frames, UTC,
   WGS84 ground coordinates, and a single meters-to-kilometers adapter. Pin Java,
   wrapper, and Earth orientation/leap-second data. Save baseline facts, contact
   evidence, threats, AND/OR proofs and risk scores before changing the engine.
   Compare all three bundled examples and numerical near/deep-space cases.
   Record and explain differences; do not tune physical values to force agreement.
2. **Standard orbit data.** Add CCSDS OMM (initially SGP4-compatible mean elements)
   and OEM import, OEM export, source preservation and frame/time/unit checks.
   Respect OEM coverage and segment boundaries. Unsupported theories fail
   explicitly. AEM attitude import follows when real attitude data is available.
3. **Attitude and antennas.** Add specified attitude laws, antenna mounting
   orientation, ground tracking/fixed pointing, and directional TX/RX gain
   patterns. Preserve sidelobes; being outside the main beam is not automatically
   proof that an RF attack is impossible. State simplified pattern/pointing
   assumptions explicitly. No full ADCS dynamics simulation in this stage.
4. **Operations and temporal integration (deferred).** Model mode schedules, active
   antennas, transmitter/receiver and service availability, station allocation,
   and mission-specific constraints. Safe mode is not a universal radio-off
   condition. A legitimate contact schedule is not itself an attack prohibition.
   Combine conditions for the particular attack step; validate order, required
   duration and persistence between steps. Do not require all sequential links
   to be simultaneously available. Missing operational data remains an explicit
   assumption/unknown, never an invented blocking fact.
5. **Eclipse-dependent operations (deferred).** Compute shadow events and apply only
   explicitly configured mission policies. Eclipse alone does not mean loss of
   power or communications. Full battery/thermal simulation is out of scope.
6. **Validation and publication.** Evaluate LEO/MEO/GEO, heterogeneous systems,
   scale, sensitivity and independent positive/negative reference cases. Compare
   logical-only, communication, pointing and operational models. Fewer paths
   alone is not evidence of correctness. Preserve input/data/model provenance.
   Present LLM assistance as expert-reviewed maintenance. Claim methodological
   novelty only where supported by implementation and related-work comparisons.

Maneuver simulation and orbit determination remain outside this revision.

## Reproducible stage 1 verification

Run `python -m tests.verify_orbit_migration --capture baseline` **before** changing
the engine, then `--capture orekit`, then `--compare`. Artifacts are written to
`examples/output/orekit_migration`, including unchanged input snapshots, full
MulVAL graphs and proofs. Captures refuse to overwrite existing runs.

## Completed stage 1

- Production geometry uses `orbit_engine.py` and `orekit_runtime.py`; there are
  no production Skyfield imports or selectable fallback. The development-only
  dependency is retained for independent comparisons.
- Pinned packages: Orekit wrapper 13.1.9.0 (Orekit 13.1.9), JPype 1.7.1,
  jdk4py 21.0.8.2 (Java 21.0.8). `pip check` passed on Python 3.13.15 / Windows.
- `satval_input_generator/data/orekit-data.zip` contains only the leap-second,
  ITRF configuration, IAU-1980 and IAU-2000 EOP files needed for this stage.
  The adjacent manifest records source commit, file hashes and archive hash.
  There are no runtime downloads or implicit zero-EOP fallbacks. Coverage in
  this pinned dataset is 1973-01-02 through 2028-01-01 UTC and includes predictions.
- JVM initialization stays in the physical preprocessing subprocess. Importing
  the web server does not start Java. GCRF positions are used for satellite-pair
  geometry and WGS84 / ITRF for ground tracking. API distances remain kilometers.
- A Windows Unicode-path workaround loads the installed JPype native extension
  from a checksum-verified ASCII temporary cache. Explicit Java class loading
  avoids the package scanner's reliance on the optional `jdk.zipfs` module.
  Neither project relocation nor global Java installation is required.
- Cache keys include dependency versions, data and manifest hashes. Full
  preprocessing provenance is included in time reports, execution metadata,
  web analysis results and downloadable execution archives. Existing analyses
  are preserved; recomputation uses new cache keys.
- TLE format/checksum errors, missing/corrupted data and dates outside EOP
  coverage fail explicitly rather than becoming zero feasible links.

### Compared results

| Scenario | Representative paths before / after | Graph nodes / edges | Facts, contact evidence, graph, proof and risk |
|---|---:|---:|---|
| RF replay example | 6 / 6 | 79 / 125 | Equal |
| Cross-satellite component example | 3 / 3 | 100 / 163 | Equal |
| Basic space-system DFD | 6 / 6 | 82 / 134 | Equal |

The comparison matches labeled graph edges and selected AND/OR proof contents,
not just path counts. Separate saved-source comparisons also passed for the
spatial-grid, goal-directed and geometry-only goal-directed contact branches.

Independent numerical comparisons covered 1,015 satellite-time samples across
the examples and Vallado verification TLEs 00005, 04632 and 08195 (near-Earth and
deep-space propagation). Maximum differences from Skyfield were:

- Native TEME positions: **0.000051 m** (rounded upward).
- GCRF/GCRS positions: **3.413 m**; velocities: **0.001225 m/s**.
- Ground range: **13.936 m**; elevation: **0.000338 degrees**.

The native-frame agreement isolates the larger differences to frame/time/Earth
orientation treatment rather than TLE propagation. The old Skyfield calculation
used bundled timescale data and no installed polar-motion table; Orekit uses the
pinned EOP data and explicit frames. These are cross-engine regression results,
not a claim of measured orbital accuracy. Threshold-adjacent scenarios can
change when these inputs/conventions change. No parameters were tuned to force
matching contact masks. All three original examples retain identical masks.

Validation: **173 Python tests passed**, including scalar/vector agreement,
SGP4/SDP4 comparisons, Earth tangency/range thresholds, invalid input failures,
data-dependent cache invalidation, and lazy web imports. Pytest disables its
faulthandler plugin per JPype guidance because HotSpot handles native faults
during normal startup/JIT; application exception reporting is unaffected.

Both original examples passed editor API import/edit/export/reimport and full
MulVAL equivalence checks. The web job runner produced **15 threats / 6 paths**
for the basic DFD and its round trip. Removing the essential vulnerability, bus,
or operation permission individually blocked the goal; removing only the bus
origin-validation weakness retained the other 3 paths.

Artifacts:

- `examples/output/orekit_migration/{baseline,orekit}/`: immutable input, source
  hashes, generated facts, full graphs/proofs and risk outputs.
- `examples/output/orekit_migration/comparison.json`, `geometry.json`, and
  `contact_modes/comparison.json`: detailed comparisons.
- `examples/output/orekit_editor_verification/verification.json`: editor checks.
- `docs/orekit-migration-validation.json`: portable summary.

Additional commands:

```powershell
.\.venv\Scripts\python.exe -m tests.verify_orbit_geometry
.\.venv\Scripts\python.exe -m tests.verify_orbit_migration --contact-modes
.\.venv\Scripts\python.exe -m satval_project.verify --with-mulval --through-editor
.\.venv\Scripts\python.exe -m tests.verify_space_example
.\.venv\Scripts\python.exe -m pytest -q
```

The contact-modes capture also refuses to overwrite existing artifacts. To rerun
a capture, first archive its previous directory. `--compare` is read-only except
for its summary file. The baseline source snapshot allows its contact calculation
to be rerun without reintroducing Skyfield into production code.

The initial RF pointing subset of stage 3 is now implemented separately (see
rf-pointing.md). Standard orbit file import/export, full attitude/mounting data,
measured patterns and exact event-based AOS/LOS remain planned. Modes and eclipse
policies are deferred. Existing fixed sampling and the 6371 km ISL obstruction
sphere are intentionally unchanged so that engine replacement is independently
verifiable. JVM startup adds fixed preprocessing overhead; no speed improvement
is claimed from these small examples.

## References

- https://pypi.org/project/orekit-jpype/
- https://test.orekit.org/site-orekit-latest/data/contexts.html
- https://test.orekit.org/site-orekit-latest/architecture/attitudes.html
- https://test.orekit.org/site-orekit-latest/architecture/ccsds.html
- https://soho.nascom.nasa.gov/soc/esr/
