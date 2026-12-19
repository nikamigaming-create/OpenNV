# OpenNV architecture

OpenNV is a first-party C# and Godot/OpenXR game implementation. C# owns binary
readers, winning records, gameplay, persistence and diagnostics. Godot owns
presentation, controller/input adaptation and OpenXR. Flat and VR share the
same gameplay and saves. Owned retail files are read-only; no retail assets or
derivatives are packaged. There is no OpenMW dependency.

## Product path

RuntimeCoordinator and its launcher select an installation, profile and mode.
RuntimeLiveContentSource reads installed resources directly. Official-content
selection excludes custom activation lists. Explicit installed selection reads
the selected plugin stack and content roots, including installed ESM/ESP mods.
Native extensions remain disabled during gameplay. Loose resources
follow resource precedence; official ESM selection does not assert that an
installation is pristine.

### Portable profile content on Windows

`-Mo2Profile` selects direct installed content and forwards the resolved
directory to Godot as `--mo2-profile`. The profile owns the entire active
order. Enabled mod folders override base Data from low to high priority,
with overwrite last. LocalSettings selects the profile's Fallout.ini for
archive ordering and its own INI layers for settings and control bindings.

For New Vegas with a winning jip_nvse.dll, the index worker runs the
[JIP game-start event](https://geckwiki.com/index.php?title=JIP_LN_NVSE_Script_Runner_Introduction)
once per content source before constructing runtime consumers. C# reads
winning loose gr_*.txt files in case-insensitive path order. This ordering
and DLL presence as a capability signal are implementation assumptions.
The runner supports numeric INI commands and, with JohnnyGuitar selected,
[custom statistic initialization](https://geckwiki.com/index.php?title=InitExtraMiscStat).
Unsupported startup statements stop loading with a diagnostic. Custom stats
start at zero. Their later modification, persistence and Pip-Boy display
and other Script Runner events remain open. This path executes no DLLs.
Missing masters or order changes reject the candidate before publication.
The default save path includes a hash of the normalized profile path.
An explicit save path still belongs to the caller. DLL loading stays off.

### Title and child pages

FalloutStartMenu owns action availability, save admission, the active child
and title retirement. The UI publishes the title to the menu registry after
indexing. Pre-world quest clocks receive menu identities with execution
disabled until the player command host exists. The settings page writes
the OpenNV mouse multiplier atomically. The native flat player combines
that preference with the owned sensitivity, inversion and FOV. Tracked
poses remain independent. Downloads lists active official add-on names
from both catalogs in load order. Credits use the bitmap font's Windows-1252
mapping unless marked as UTF-8.

Settings, Downloads and the title save browser hide the action list while
keeping the background and music alive. NativeTitleStyle resolves the owned
font, colors, row height, widths, textures and focus and click sounds.
NativeTitlePage centers and scales the child controls and scrolls with focus.
RuntimeSaveSlotCatalog limits the selection and load target to the visible
page, including after a refresh shortens the list.

NativeXrCanvas waits for a tracked head pose before placing a modal panel.
Its world transform stays fixed until the modal closes or tracking drops.
When tracking returns, the panel anchors one unit forward from the new pose.
The headless --xr-rig-proof uses a disposable gameplay save and checks the
surface transform and pointer with synthetic poses. It cannot verify delivery
to the headset.

OpenNV reads UI Scale, Turning and Turn Speed from the selected TTWVR
INI when launching in OpenXR. VR Settings stores accepted changes beside
the OpenNV settings file. Restoring the installed values removes this
override. OpenNV interprets speed as degrees per second at full stick
deflection and scale as a percentage of the stereo panel width. These
interpretations have no matched native calibration. The other INI options
and the plugin's native settings callbacks remain unimplemented.

Movie layers keep their original parent during XR projection because
leaving the scene releases the world pause and decoder. The XR viewport
continues drawing the surface while the movie owns the pause.

The TTW_EnableRadioFix command controls parent-world transmission to
child worlds and linked interiors for worldspace stations. The switch
invalidates reception calculations and persists with discovery history.
Radius and cell-only stations keep their original range tests. Malformed
quest locals stay visible as failed instances without aborting other
quests on later ticks.

After building Debug, run scripts/Test-StartMenu.ps1 with -Godot, -DataRoot,
-Campaign, -ExpectedAddons and optionally -Mo2Profile. The test uses a
disposable settings and save directory, headless input and no frame capture.

### Native plugin diagnostics

NativePluginGuestMemoryProbe can run one trusted Windows x86 plugin per
fresh companion process. Each command takes the companion path, plugin
path and expected plugin SHA-256 in that order. Use the built companion
from Build-NativePluginDomain.ps1 in a disposable working directory.
Only supply a trusted plugin and trusted dependencies. These commands
execute native code with the caller's permissions. The hash pins the
primary DLL only. A child process bounds lifetime but provides no security
sandbox. The separate --audit-owned-memory mode remains read-only.

* --query-trusted-nvse runs module entry and NVSEPlugin_Query.
* --initialize-trusted-nvse also runs NVSEPlugin_Load after query acceptance.
* --post-load-trusted-nvse also sends PostLoad and PostPostLoad in order
  to the registered NVSE listener after successful initialization.

Optional trailing arguments `--reference-layout <owned-x86-executable>`
compare a fault target to the preferred section ranges read from disk.
The executable is never started or mapped as code. Only the access type,
memory state, section category and origin category appear in diagnostics.
Range overlap alone cannot identify a function or establish the cause.

The host uses the [xNVSE plugin API](https://github.com/xNVSE/NVSE/blob/6.4.9/nvse/nvse/PluginAPI.h)
with version identifiers 6.4.9 and 1.4.0.525. It supplies its own runtime
directory and single-plugin messaging v4. No other plugin is present to
receive broadcasts. Command table v2 accepts plugin descriptors with explicit
handlers during Load. The child owns stable descriptor copies and exposes
their parent only after Load succeeds. IPC v3 carries C# script names and
aliases for collision checks and unresolved opcode reporting, optional
reference section ranges and a 266-key input snapshot. Data v4 supplies the
startup save-preload count and the [input singleton](https://github.com/xNVSE/NVSE/blob/6.4.9/nvse/nvse/Hooks_DirectInput8Create.h).
C# retains physical observations and processes returned hold, tap and disable
flags in the diagnostic only. A separate instance in FalloutScriptEvents
owns the gameplay key state. Script queries select game, raw or inserted
observations and can exclude disabled keys. Enumeration orders keys by
scan code and excludes unbound code 255 and wheel directions. No diagnostic
plugin can supply player input. Buffered input, other data lookups and cache
invalidation fail closed. Console v3 supports the three xNVSE version
queries without a reference and honors output suppression. Other commands
and reference-bound execution fail. Built-in command handlers, the default parser, version
constraints and contiguous enumeration remain unsupported and fail the probe.
Unavailable interfaces return null and remain in the
ordered diagnostic even if the plugin accepts them. Unsupported calls,
missing interfaces, rejected entry points and faults produce a failing
exit status. Only the separate authored fixture gate runs in CI. None of
these probes establishes game-object, graphics, save or headset support.

RuntimeCoordinator.NativeOwned constructs source-authored cells and references.
RuntimeNativeQuestScripts advances the authoritative script runtime.
RuntimeNativeOpeningStageDriver connects quest, conversation, package, combat,
inventory and world owners. RuntimeNativePlayer owns locomotion and actions.
Existing door and exterior-streaming owners load connected spaces. Persistent
campaign snapshots retain gameplay state for both flat and OpenXR continuation.

FalloutConditionRuntime shares query semantics across actor packages, dialogue,
idle, quest, menu, terminal, unloaded-reference and parsed-script consumers.
FalloutConditionScope resolves invocation subjects; FalloutConditionQuery keeps
script-bound forms distinct from raw declaring-plugin FormIDs. Capabilities
query existing state owners, with physical/native process predicates delegated
to their actual actor or player adapters. Retiring an owner removes its callback;
an absent owner never supplies a false/zero result. Ordered CTDA evaluation owns
comparisons and lazy OR, including source-global comparisons. GetInWorldspace
compares the current exterior CELL's enclosing WRLD identity. GetInCellParam
selects its explicit reference before applying the shared cell prefix rules.
The compiled SCDA VM and parsed SCTX paths require separate execution evidence.

Content.Definitions owns source condition-function and actor-value identifiers,
canonical names and aliases, with neutral metadata references. It depends on
neither Godot nor mutable gameplay owners. Readers preserve raw source fields;
runtime dispatch consumes typed identifiers; state owners decide which values
and formulas they can provide; Godot/native adapters publish actual process
state. SourceSlot/SourceIndex/UserSlot, limb lookup and script query binding use
the same cached identifier/name definition. Recognizing an identifier does not
create a state pool or authorize a default result.

FalloutFormList keeps winning source declarations immutable. The world-owned
FalloutFormListState supplies ordered mutable additions and atomic validated
restoration to every live list consumer. FalloutActorAiData caches immutable
selected-template metadata; actor/player pools retain independent modifiers and
provenance. FalloutActorValueCommands owns shared argument and pool semantics;
script adapters route health/limb restoration to their existing specialized owners.
These state owners do not depend on presentation or create dynamic references.
FalloutEngineIdentity binds named reserved identities into the stack namespace;
recognizing PlayerRef does not require a placed source record or create its base
state. Base/actor-value queries still require their actual source and state owners.

NativeXrRig adapts tracked head/controller poses and ordinary action input to the
same player. RuntimeNativePlayerActor owns body, hands and weapon presentation.
NativeOwnedPipBoy renders the shared menu on the equipped wrist device.
NativeXrCanvas renders ordinary menus on a stereo surface. Input ownership must
release when a menu closes, tracking disappears or a session retires.

## Implementation discipline

Keep one owner per state transition and avoid parallel gameplay paths. Decode
and reuse resources in process; transformed retail assets are not launch inputs.
Immutable declaration indexes live with the plugin stack; fresh gameplay owners
reuse them while retaining independent activation clocks and radio discovery.
Source preparation is cancellable and never publishes partial indexes.
Do not introduce named-location exceptions, proxy actors or forced quest success.
Implement missing behavior at its real owner and keep unsupported behavior visible.
Use bounded, relevant checks and ordinary gameplay to assess the result. Record
counts and plausible images do not establish campaign completion or parity.

Original classic glTF meshes keep their linear vertex colors. Plain opaque
double-sided vertex-painted surfaces use a PBR render-input adapter for
Compatibility; source-palette and textured materials retain their existing owners.
Starting a player reuses a preview only when its source MAP hash, path and
elevation match, avoiding a duplicate world.

The incomplete mandatory source-Main/Player model was removed during the October
17 recovery. Its prior work remains in Git history. New mechanics must integrate
with the playable implementation rather than recreate a compulsory unfinished
scheduler. Implementation details may be replaced freely when source behavior
and practical validation justify the change.
