// Keep display labels in the project. MulVAL references stable DFD IDs.
export const fixedRoles = {
  "Space Segment Communication Module Process": ["com"],
  "Space Segment Command and Data Handling Module Process": ["cdh"],
  "Space Segment Attitude Control Module Process": ["adcs"],
  "Space Segment Propulsion Module Process": ["propulsion"],
  "Space Segment Electrical Power Module Process": ["eps"],
  "Space Segment PNT Payload Module Process": ["pnt_receiver"],
  "Space Segment Scientific Payload Module Process": ["payload"],
  "File System": ["file_system"],
  Database: ["store"],
  "Generic Space System Data Store": ["store"],
  "Ground Segment Transmission and Reception Module Process": ["com"],
  "Ground Segment Access Terminal Module Process": ["gateway"],
  "OS Process": ["operating_system"],
};
const distinct = (values) => [...new Set(values)];
const radio = "Space Segment Communication Module Process";
const empty = (value) => value === "" || value == null;
export const credentialUses = ["login", "read", "write", "command", "schedule"];
export function onboardCommandFlow(model, edge) {
  if (!edge || !["generic", "intra_segment"].includes(edge.kind) || !edge.data.includes("command")) return false;
  const from = model.nodes.find(n => n.id === edge.from);
  const to = model.nodes.find(n => n.id === edge.to);
  return Boolean(from && to && from.id !== to.id && from.asset === to.asset &&
    model.groups.some(g => g.id === from.asset && g.kind === "sat"));
}
export function groundSessionTargets(credential, model) {
  if (credential.type !== "credential" || credential.scope !== "login") return [];
  const ground = new Set(model.groups.filter(g => g.kind === "ground").map(g => g.id));
  const services = model.nodes.filter(n => ground.has(n.asset) && isService(n));
  if (!services.some(n => n.id === credential.service)) return [];
  return services.filter(n => n.id !== credential.service);
}
export const serviceUses = ["schedule", "rf_receive", "rf_transmit", "data_egress", "command", "monitor", "launch"];
export const isProvider = (g) => ["ground", "ground_service", "supplier", "partner"].includes(g.kind);
export const isService = (n) => n.st.includes("Process") || n.st.endsWith("Proces") ||
  ["Boot Loader", "Database", "File System", "Generic Space System Data Store"].includes(n.st);
export const isPlatform = (type) => ["satellite", "coorbital_satellite"].includes(type);
export const isMountable = (r) => r.mode === "held" && !isPlatform(r.type) &&
  !["credential", "service_right"].includes(r.type);

export function assumptionIssue(r, model) {
  const providerExists = () => model.groups.some((g) => g.id === r.provider && isProvider(g));
  if (r.mode === "possible")
    return providerExists() ? "" : "Select an acquisition source in the DFD.";
  if (r.mode !== "held") return "Specify whether the resource is initially held or can be acquired.";
  if (r.assetRef) {
    if (!isPlatform(r.type) || !model.groups.some((g) => g.kind === "sat" && g.id === r.assetRef))
      return "Select a satellite in the current DFD.";
    if (model.resources.some((item) => item.id !== r.id && item.assetRef === r.assetRef))
      return "This DFD satellite is already registered under another initial asset.";
  }
  if (r.type === "credential" && (!model.nodes.some((n) => n.id === r.service && isService(n)) ||
      !credentialUses.includes(r.scope)))
    return "Select the DFD service and permission scope for the credential.";
  if (r.sessionTarget && !groundSessionTargets(r, model).some(n => n.id === r.sessionTarget))
    return "Reselect the ground management element reachable with this login.";
  if (r.type === "service_right" && (!providerExists() || !serviceUses.includes(r.scope)))
    return "Select the service provider that issued the access right and its scope.";
  const supplierModules = r.modules?.length ? r.modules : [r.module].filter(Boolean);
  if (r.type === "supplier_insider" &&
      (!model.groups.some(g => g.id === r.provider && g.kind === "supplier") ||
       !supplierModules.length || supplierModules.some(module =>
         !model.nodes.some(n => n.id === module &&
           model.groups.some(g => g.id === n.asset && g.kind === "sat") &&
           [...(fixedRoles[n.st] || []), ...(n.v.roles || [])].includes("software_module")))))
    return "Select the supplier and satellite software module modifiable before launch.";
  if (r.mount?.length && (!isPlatform(r.type) ||
      r.mount.some((id) => !model.resources.some((item) => item.id === id && isMountable(item)))))
    return "Reselect onboard equipment from the initially held resources.";
  if (model.scenario.link_mode === "off" && r.contact === "assumed" &&
      !model.edges.some(f => f.id === r.flow && f.v.medium !== "optical" &&
        ((r.type === "rf_receiver" && ["uplink", "downlink"].includes(f.kind)) ||
         (r.type === "rf_transmitter" && f.kind === "uplink"))))
    return "For an OFF contact assumption, select an RF receiver and an uplink or downlink, or an RF transmitter and an uplink.";
  return "";
}
const utc = (value) => value && value.replace(/Z$/, "") + "Z";
function spacecraftChannel(channel) {
  if (!channel) return undefined;
  const { modulation, waveform, ...numbers } = channel;
  return { ...numbers,
    modulations: modulation ? [modulation] : channel.modulations,
    waveforms: waveform ? [waveform] : channel.waveforms };
}
function compileOrbit(model, settings, system) {
  const sc = model.scenario,
    profiles = sc.profiles,
    sats = [],
    stations = [];
  const frequencies = { ...(sc.frequencies || {}) };
  if (sc.freq_name || sc.freq_hz) {
    if (!sc.freq_name || !(Number(sc.freq_hz) > 0))
      throw Error("A frequency name and positive Hz value are required.");
    frequencies[sc.freq_name] = Number(sc.freq_hz);
  }
  for (const g of model.groups) {
    const p = profiles[g.id] || {};
    if (g.kind === "sat" && (p.line1 || p.line2)) {
      if (!p.line1 || !p.line2)
        throw Error(g.name + ": enter both TLE lines.");
      sats.push({
        id: g.id,
        orbit: { tle: { name: g.id, line1: p.line1, line2: p.line2 } },
        rf: {
          ...(p.rf || {}),
          uplink_rx: spacecraftChannel(p.rf?.uplink_rx),
          downlink_tx: spacecraftChannel(p.rf?.downlink_tx),
          uplink_freq: p.up || p.rf?.uplink_freq,
          downlink_freq: p.down || p.rf?.downlink_freq,
        },
        isl: p.isl,
      });
    }
    if (g.kind === "ground") {
      if (p.start || p.end || p.mission) {
        if (!p.start || !p.end || !p.mission || p.end <= p.start)
          throw Error(g.name + ": check the served satellite and start and end times.");
        settings.station_operations.push({
          station: g.id,
          satellite: p.mission,
          start_utc: utc(p.start),
          end_utc: utc(p.end),
        });
      }
      if (!empty(p.lat) || !empty(p.lon)) {
        if (
          empty(p.lat) ||
          empty(p.lon) ||
          Math.abs(+p.lat) > 90 ||
          Math.abs(+p.lon) > 180
        )
          throw Error(g.name + ": check latitude and longitude.");
        stations.push({
          id: g.id,
          location: { lat_deg: +p.lat, lon_deg: +p.lon, alt_m: +p.alt || 0 },
          rf: {
            ...(p.rf || {}),
            uplink_tx: {
              ...p.rf?.uplink_tx,
              freq: p.up || p.rf?.uplink_tx?.freq,
            },
            downlink_rx: {
              ...p.rf?.downlink_rx,
              freq: p.down || p.rf?.downlink_rx?.freq,
            },
          },
        });
      }
    }
  }
  // A drawn mission role with no narrower operation schedule uses the
  // analysis interval. An explicit station schedule still takes precedence.
  for (const role of system.ground_roles) {
    const p = profiles[role.station] || {};
    if (p.start || p.end || p.mission) continue;
    if (!sats.some(s => s.id === role.satellite) ||
        !stations.some(s => s.id === role.station) ||
        settings.station_operations.some(r => r.station === role.station && r.satellite === role.satellite)) continue;
    settings.station_operations.push({
      station: role.station,
      satellite: role.satellite,
      start_utc: utc(sc.start),
      end_utc: utc(sc.end),
    });
  }
  if (!sats.length) return null;
  return {
    time: {
      start_utc: utc(sc.start),
      end_utc: utc(sc.end),
      step_seconds: Number(sc.step),
    },
    frequency_map: frequencies,
    entities: {
      satellite: sats,
      ground_station: stations[0],
      attacker: { id: "unlocated_actor" },
    },
    additional_ground_stations: stations.slice(1),
    isl_constraints: {
      max_range_km: empty(sc.isl_range) ? undefined : +sc.isl_range,
      check_earth_los: sc.los !== "not_used",
    },
  };
}
export function compileModel(model, stencils) {
  const sc = model.scenario;
  const system = {
    assets: model.groups.map((g) => ({
      id: g.id,
      kind: { sat: "satellite", ground: "ground_station" }[g.kind] || g.kind,
    })),
    units: [],
    flows: [],
    ground_roles: [],
    public_material: [],
  };
  const attacker = {
    initial_control: [],
    procurement_options: [],
    mounted_equipment: [],
    credentials: [],
    service_rights: [],
    supplier_accesses: [],
    tool_target_roles: [],
  };
  const settings = {
    entry_points: [sc.entry],
    link_mode: sc.link_mode || "on",
    initial_modes: { ...sc.modes },
    attacker,
    goal: {
      target: sc.target,
      technique: sc.goal,
      ...(sc.goal === "EXF-0003.02" ? { flow: sc.goal_flow, data_kind: sc.goal_data } : {}),
    },
    events: [],
    station_operations: [],
    attacker_rf_targets: [],
  };
  for (const n of model.nodes) {
    if (n.st.includes("Boundary") || n.st === "Free Text Annotation") continue;
    const v = n.v,
      stock = v.stock || [],
      roles = [...(fixedRoles[n.st] || []), ...(v.roles || [])];
    if (v.ai === "used") {
      if (
        !model.edges.some(
          (e) => e.to === n.id && (e.id === v.model || e.from === v.model),
        )
      )
        throw Error(
          n.name + ": select an AI model input flow or connected data store.",
        );
      roles.push("ai_model");
    }
    const unit = {
      id: n.id,
      asset: n.asset,
      roles: distinct(roles),
      functions: distinct([
        ...(n.st === radio ? ["command_receive", "telemetry_transmit"] : []),
        ...(v.functions || []),
      ]),
      operator: v.operator || undefined,
      safe_callable: v.safe_actions || [],
      interfaces: v.interfaces || [],
      auth_processor_for: v.auth ? [v.auth] : [],
      stores: [],
      records: [],
    };
    for (const row of stock) {
      if (!row.subject)
        throw Error(n.name + ": select the asset described by the stored data.");
      unit.stores.push({ kind: row.kind, subject: row.subject });
      if (row.scope === "public")
        system.public_material.push({ subject: row.subject, kind: row.kind });
      if (row.origin) unit.records.push({ flow: row.origin, kind: row.kind });
    }
    for (const g of model.groups.filter((g) => g.kind === "sat")) {
      const role = v["role_" + g.id];
      if (!role || role === "unknown" || !model.groups.some(g => g.id === n.asset && g.kind === "ground")) continue;
      const prior = system.ground_roles.find(
        (r) => r.station === n.asset && r.satellite === g.id,
      );
      if (prior && prior.role !== role)
        throw Error(
          g.name + ": mission roles for the same ground station conflict.",
        );
      if (!prior)
        system.ground_roles.push({ station: n.asset, satellite: g.id, role });
    }
    system.units.push(unit);
  }
  for (const e of model.edges) {
    const v = e.v,
      protection = {};
    const supports = (field) => !stencils || stencils.get(e.st)?.field_groups.includes(field);
    if (supports("command_auth") && e.data.includes("command") && v.command_auth)
      protection.source_auth = v.command_auth;
    if (e.kind === "intra_segment" && v.bus_integrity)
      protection.bus_source_auth = v.bus_integrity;
    if (e.kind === "intra_segment" && v.partition_isolation)
      protection.partition_isolation = v.partition_isolation;
    if (supports("content_encryption") && v.content_encryption)
      protection.content_encryption = v.content_encryption;
    const band = supports("rf_link_class") && v.medium || "unknown";
    system.flows.push({
      id: e.id,
      from: e.from,
      to: e.to,
      kind: e.kind,
      carries: e.data,
      ...(v.commandRoutes?.length ? { command_routes: v.commandRoutes } : {}),
      protection,
      safe_features:
        supports("safe_flow_behavior") && (e.kind === "downlink" || e.data.includes("command")) ? v.safe || [] : [],
      medium: band === "optical" ? "optical" : "rf",
      band,
    });
  }
  if (settings.link_mode === "on") {
    for (const kind of sc.public || []) {
      if (!sc.public_subject)
        throw Error("Select the asset referenced by the public material.");
      system.public_material.push({ subject: sc.public_subject, kind });
    }
  }
  if (sc.event) {
    if (!sc.event_target) throw Error("Select the target element of the external event.");
    if (settings.link_mode === "off" && !sc.event_basis?.trim())
      throw Error("Describe the event assumption in OFF mode.");
    settings.events.push({ target: sc.event_target, event: sc.event,
      ...(sc.event_basis ? { basis: sc.event_basis.trim() } : {}) });
  }
  for (const r of model.resources) {
    const issue = assumptionIssue(r, model);
    if (issue) throw Error(r.name + " · " + issue);
    if (r.mode === "possible") {
      attacker.procurement_options.push({
        id: r.id,
        type: r.type,
        provider: r.provider,
      });
      continue;
    }
    const resourceId = r.assetRef || r.id;
    attacker.initial_control.push({
      id: resourceId,
      type: r.type,
      bands: r.band && r.band !== "unknown" ? [r.band] : [],
    });
    if (r.flow)
      settings.attacker_rf_targets.push({ resource: r.id, flow: r.flow,
        assumed_reach: r.contact === "assumed" });
    if (r.type === "credential") {
      attacker.credentials.push({
        resource: r.id,
        service: r.service,
        use: r.scope,
        ...(r.sessionTarget ? { session_target: r.sessionTarget } : {}),
      });
    }
    if (r.type === "service_right") {
      attacker.service_rights.push({
        resource: r.id,
        provider: r.provider,
        use: r.scope,
      });
    }
    if (r.type === "supplier_insider") {
      for (const module of (r.modules?.length ? r.modules : [r.module]))
        attacker.supplier_accesses.push({
          resource: r.id,
          supplier: r.provider,
          module,
        });
    }
    if (r.role)
      attacker.tool_target_roles.push({ resource: r.id, role: r.role });
    for (const instrument of r.mount || [])
      attacker.mounted_equipment.push({ instrument, platform: resourceId });
  }
  return { system, settings, orbit: settings.link_mode === "off" ? null : compileOrbit(model, settings, system) };
}
