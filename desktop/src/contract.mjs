import launcherState from "./launcher-state.json" with { type: "json" };
import { isXrPresentation, resolveRuntimeCampaign, validateRuntimeManifest } from "./runtime-manifest-contract.mjs";
export {
  FO3_STAGE10_ROUTE_CONTRACT,
  preflightFo3Stage10Launch,
  probeFo3Stage10Launch
} from "./fo3-stage10-routing-contract.mjs";

function deepFreeze(value) {
  if (!value || typeof value !== "object" || Object.isFrozen(value)) return value;
  for (const child of Object.values(value)) deepFreeze(child);
  return Object.freeze(value);
}

const CONTRACT = deepFreeze(launcherState);
export const LAUNCHER_STATE_SCHEMA = CONTRACT.schema;
export const CAMPAIGNS = CONTRACT.campaigns;
export const EXTENDER_LAYERS = CONTRACT.extenderLayers;
export const TTW_OPENING_ROUTE_IDS = Object.freeze(["ttw-fo3", "ttw-fnv"]);

const TTW_OPENING_ROUTE_ID_SET = new Set(TTW_OPENING_ROUTE_IDS);
const SHA256_PATTERN = /^[0-9a-f]{64}$/u;

function liveRetailArguments(dataRoot, campaign) {
  if (typeof dataRoot !== "string" || !dataRoot ||
      !["fallout-new-vegas", "fallout-3"].includes(campaign)) {
    throw new Error("The live retail Data folder is unavailable.");
  }
  return [
    "--data-root", dataRoot,
    "--campaign", campaign
  ];
}

function defaultRuntime(platform) {
  const windows = platform === "win32";
  return {
    status: windows ? "runtime-searching" : "portable-shell",
    platform,
    label: windows ? CONTRACT.copy.runtimeSearching : CONTRACT.copy.portableShell,
    canLaunch: false,
    openXrLaunchable: false,
    openXrHardwareValidated: false,
    source: "offline"
  };
}

const hostPlatform = typeof process === "undefined" ? "web" : process.platform;

export function createOfflineState({ platform = hostPlatform } = {}) {
  return {
    schema: LAUNCHER_STATE_SCHEMA,
    product: CONTRACT.product,
    campaignRule: CONTRACT.campaignRule,
    jamRule: CONTRACT.jamRule,
    campaigns: CAMPAIGNS.map((campaign) => ({
      ...campaign,
      ready: false,
      readiness: CONTRACT.copy.readinessUnavailable
    })),
    extenderLayers: EXTENDER_LAYERS,
    runtime: defaultRuntime(platform),
    mods: CONTRACT.mods
  };
}

export function mergeRuntimeState(
  baseState,
  runtimeState,
  {
    fallout1Profile = null,
    fallout2Profile = null,
    fallout3Profile = null,
    newVegasProfile = null,
    ttwProfile = null,
    jamProfile = null
  } = {}
) {
  if (!runtimeState || !Array.isArray(runtimeState.campaigns)) return baseState;
  validateRuntimeManifest(runtimeState);

  const campaigns = baseState.campaigns.map((campaign) => {
    const availability = resolveRuntimeCampaign(runtimeState, campaign);
    const profileRequired = ["fallout1", "fallout2", "newvegas", "fallout3", "ttw"].includes(campaign.id);
    const requiredProfile = campaign.id === "fallout1"
      ? fallout1Profile
      : campaign.id === "fallout2"
        ? fallout2Profile
      : campaign.id === "newvegas"
        ? newVegasProfile
      : campaign.id === "fallout3"
        ? fallout3Profile
      : campaign.id === "ttw"
        ? ttwProfile
        : null;
    const profileReady = !profileRequired || Boolean(requiredProfile?.ready);
    const presentations = Object.keys(availability.presentations).filter(
      (id) => availability.presentations[id].launchable);
    const ready = availability.launchable && profileReady;
    return {
      ...campaign,
      presentations,
      presentationStatus: availability.presentations,
      previewOnly: presentations.length > 0 &&
        presentations.every((id) => availability.presentations[id].previewOnly),
      ready,
      readiness: ready
        ? availability.status
        : (profileRequired && availability.launchable
          ? (requiredProfile?.message || CONTRACT.copy.readinessUnavailable)
          : availability.status),
      jamReady: Boolean(campaign.jam && jamProfile?.ready &&
        runtimeState.campaigns.some((entry) => entry.id === "JAM" && entry.launchable)),
      jamReadiness: jamProfile?.message || CONTRACT.copy.jamProfileUnavailable,
      unavailableDlc: availability.unavailableDlc
    };
  });

  const declaredRuntime = runtimeState.runtime ?? {};
  const openXr = declaredRuntime.presentationModes?.openxr ?? {};
  const canLaunch = Boolean(declaredRuntime.canLaunch) && campaigns.some((campaign) => campaign.ready);
  return {
    ...baseState,
    campaigns,
    runtime: {
      ...baseState.runtime,
      status: String(declaredRuntime.status || "connected"),
      label: String(declaredRuntime.label || CONTRACT.copy.runtimeConnected),
      canLaunch,
      openXrLaunchable: Boolean(openXr.launchable),
      openXrHardwareValidated: Boolean(openXr.hardwareValidated),
      openXrStatus: String(openXr.status || "unavailable"),
      source: "runtime-manifest"
    },
    installer: runtimeState.installer ?? null
  };
}

export function validateLaunchRequest(request) {
  const routeId = String(request?.campaign ?? "").toLowerCase();
  const ttwOpening = TTW_OPENING_ROUTE_ID_SET.has(routeId) ? routeId : null;
  const campaign = CAMPAIGNS.find((entry) =>
    entry.id === (ttwOpening ? "ttw" : routeId));
  if (!campaign) throw new Error(CONTRACT.copy.invalidCampaign);
  if (campaign.id === "ttw" && !ttwOpening) {
    throw new Error(CONTRACT.copy.ttwOpeningRequired);
  }
  if (request?.enableJam && !campaign.jam) {
    throw new Error(CONTRACT.copy.jamUnavailable);
  }
  if (request?.enableVr && !campaign.openXr) {
    throw new Error(CONTRACT.copy.openXrUnavailable);
  }
  const presentation = String(
    request?.presentation ||
    (request?.enableVr ? "openxr" : campaign.defaultPresentation || "flat"));
  if (Array.isArray(campaign.presentations) && !campaign.presentations.includes(presentation)) {
    throw new Error(CONTRACT.copy.invalidPresentation);
  }
  return {
    campaign,
    routeId,
    ttwOpening,
    enableJam: Boolean(request?.enableJam),
    enableVr: isXrPresentation(presentation),
    presentation
  };
}

export function directLaunchArguments(request, state) {
  const { campaign, presentation, enableJam } = validateLaunchRequest(request);
  const selected = state.campaigns.find((entry) => entry.id === campaign.id);
  if (!selected?.ready || !selected.presentations.includes(presentation) || !state.runtime.canLaunch)
    throw new Error(selected?.presentationStatus?.[presentation]?.status || CONTRACT.copy.invalidPresentation);
  if (campaign.id === "ttw") throw new Error(CONTRACT.copy.ttwInteractiveAdapterUnavailable);
  if (enableJam) throw new Error(CONTRACT.copy.jamUnavailable);
  const profile = state.profiles[campaign.id === "newvegas" ? "newVegas" : campaign.id];
  if (!profile?.ready || !profile.dataRoot || !profile.savePath)
    throw new Error(CONTRACT.copy.readinessUnavailable);
  return [
    "-Direct", "-Game", campaign.id, "-Presentation", presentation,
    "-DataRoot", profile.dataRoot, "-SavePath", profile.savePath,
    ...(request.fullscreen ? ["-Fullscreen"] : [])
  ];
}

export function createRuntimeArguments(
  { campaign, ttwOpening, enableJam, enableVr, presentation },
  {
    fallout1Profile = null,
    fallout2Profile = null,
    fallout3Profile = null,
    newVegasProfile = null,
    ttwProfile = null,
    jamProfile = null,
    modStack = null
  } = {}
) {
  if (campaign.id === "fallout1") {
    if (!fallout1Profile?.ready || !fallout1Profile?.dataRoot || !fallout1Profile?.savePath)
      throw new Error(CONTRACT.copy.fallout1ProfileUnavailable);
    if (!["forward_plus", "mobile", "gl_compatibility"].includes(campaign.desktopRenderingMethod)) {
      throw new Error("Fallout 1 has no valid desktop rendering method.");
    }
    return [
      "--xr-mode", enableVr ? "on" : "off",
      "--rendering-method", campaign.desktopRenderingMethod,
      "--",
      "--data-root", fallout1Profile.dataRoot,
      "--campaign", "fallout-1",
      "--presentation", presentation,
      "--save-path", fallout1Profile.savePath,
      ...(newVegasProfile?.ready && newVegasProfile?.dataRoot
        ? ["--appearance-data-root", newVegasProfile.dataRoot] : []),
      ...(fallout3Profile?.ready && fallout3Profile?.dataRoot
        ? ["--world-fallout3-data-root", fallout3Profile.dataRoot] : [])
    ];
  }
  if (campaign.id === "fallout2") {
    if (!fallout2Profile?.ready || !fallout2Profile?.dataRoot || !fallout2Profile?.savePath)
      throw new Error(CONTRACT.copy.fallout2ProfileUnavailable);
    if (!["forward_plus", "mobile", "gl_compatibility"].includes(campaign.desktopRenderingMethod)) {
      throw new Error("Fallout 2 has no valid desktop rendering method.");
    }
    return [
      "--xr-mode", enableVr ? "on" : "off",
      "--rendering-method", campaign.desktopRenderingMethod,
      "--windowed",
      "--resolution", "1280x720",
      "--",
      "--data-root", fallout2Profile.dataRoot,
      "--campaign", "fallout-2",
      "--presentation", presentation,
      "--save-path", fallout2Profile.savePath,
      ...(newVegasProfile?.ready && newVegasProfile?.dataRoot
        ? ["--appearance-data-root", newVegasProfile.dataRoot] : []),
      ...(fallout3Profile?.ready && fallout3Profile?.dataRoot
        ? ["--world-fallout3-data-root", fallout3Profile.dataRoot] : [])
    ];
  }
  if (campaign.id === "fallout3") {
    if (!fallout3Profile?.ready || !fallout3Profile?.dataRoot || !fallout3Profile?.savePath) {
      throw new Error(CONTRACT.copy.fallout3ProfileUnavailable);
    }
    return [
      "--xr-mode", enableVr ? "on" : "off", "--",
      ...liveRetailArguments(fallout3Profile.dataRoot, "fallout-3"),
      "--presentation", presentation,
      "--opening-menu",
      "--save-path", fallout3Profile.savePath
    ];
  }
  if (campaign.id === "newvegas") {
    if (!newVegasProfile?.ready || !newVegasProfile?.dataRoot || !newVegasProfile?.savePath) {
      throw new Error("The New Vegas live Data folder is unavailable.");
    }
    const args = [
      "--xr-mode", enableVr ? "on" : "off", "--",
      ...liveRetailArguments(newVegasProfile.dataRoot, "fallout-new-vegas"),
      "--presentation", presentation,
      "--opening-menu",
      "--save-path", newVegasProfile.savePath
    ];
    if (enableJam) {
      if (!jamProfile?.ready) throw new Error(CONTRACT.copy.jamProfileUnavailable);
      args.push("--enable-jam", "--jam-profile", jamProfile.path);
    }
    if (enableVr) args.push("--vr");
    return args;
  }
  if (!ttwProfile?.validated || !ttwProfile?.sourceNamespacePath ||
      !ttwProfile?.saveCompatibilityId) {
    throw new Error(CONTRACT.copy.ttwProfileUnavailable);
  }
  const opening = ttwProfile.openings?.[ttwOpening];
  if (!opening?.interactiveReady) {
    throw new Error(opening?.blocker || CONTRACT.copy.ttwOpeningUnavailable);
  }
  throw new Error(CONTRACT.copy.ttwInteractiveAdapterUnavailable);
}

export function createTtwOpeningProofArguments(
  ttwOpening,
  ttwProfile,
  { mode, reportPath } = {}
) {
  if (ttwOpening !== "ttw-fo3") {
    throw new Error(CONTRACT.copy.ttwFnvProofUnavailable);
  }
  const opening = ttwProfile?.openings?.[ttwOpening];
  if (!ttwProfile?.validated || !opening?.proofValidated ||
      !opening?.proofProfilePath || !ttwProfile?.savePath) {
    throw new Error(CONTRACT.copy.ttwProfileUnavailable);
  }
  if (!["apply", "restore"].includes(mode) || !reportPath) {
    throw new Error(CONTRACT.copy.ttwProofArgumentsInvalid);
  }
  return [
    "--xr-mode", "off", "--",
    "--ttw-fo3-opening-profile", opening.proofProfilePath,
    "--ttw-fo3-opening-proof", mode,
    "--save-path", ttwProfile.savePath,
    "--report", reportPath
  ];
}
