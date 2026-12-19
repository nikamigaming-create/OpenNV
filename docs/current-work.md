# Current work

## Owner and current instruction

Root owns integration. The November 8 user instruction authorizes resumption of
implementation against the durable complete-game plan in
[implementation-plan.md](implementation-plan.md) and the private FNV reference
checkout (`local/fnv-decomp-reference`). Implementation remains offline-first
during M0–M6 before advancing to integrated route gates in M7; no background
campaign or recording is active.

## Verified state

M1 is merged with compiled
SCDA operand/expression decoding, the compiled VM and its connection to the
existing dialogue, package, patrol, quest-stage, terminal and reference script
owners. Form-list AddItem/RemoveItem operands, actor ghost state and the
MoveToMarker command family are added as general owners those programs use.

Private reference checkout local/fnv-decomp-reference is pinned at
91e1b6e8d8bb0f9a33e8cf88e77268757449e0a6. No reference implementation was
copied into OpenNV; knowledge-graph name/family links remain candidates.

The selected official stacks contain 628,463 winning FNV records and 930,306
FO3 records. All 14,476 FNV and 11,781 FO3 SCDA fields decode into 141,923 and
93,827 typed instructions with zero failures. All four compiled-only programs
(FalloutNV.esm:0f246d, FalloutNV.esm:1377d1, LonesomeRoad.esm:00d9d5,
Fallout3.esm:063bfc) execute through real state owners via
`--audit-compiled-scripts`. Broad audits retain 15 FNV and 11 FO3
structural/source failures and return nonzero; they do not create world
instances or establish gameplay readiness.

Synthetic VM, framing, graph and integer-cell contracts pass. Executing
individual programs does not establish event timing, every command guard,
campaign continuation or retail parity. No campaign acceptance is claimed.

## Retained evidence and next owner

Selected audits: local/knowledge-audit-20261107/fnv-full and fo3-full.
Current graph: local/runtime-knowledge-20261107. Keep current outputs, not
duplicate archives. See runtime-knowledge-graph.md and
compiled-script-contracts.md for commands, contracts and proof limits.

The current user-directed interruption restores experimental classic OpenXR
presentation: FO1/FO2 owned map views and original menus/HUD share the normal
classic session. Classic modal canvases retain their parents so entering VR
does not close inventory through an unintended tree-exit callback. Controller
ground selection uses the ordinary movement owner; unsupported combat remains
visible. These changes do not restore the earlier FPS combat implementation.

The requested local combat video is a separately recovered August 31 demo
from 0f5f011e, with a stereo observer following its existing camera and original
UI. It is not footage of current-main combat, physical headset acceptance, or
retail parity. Recovery code and reproduction instructions are kept locally;
owned generated inputs are disposable after the requested video is exported.

Owned-data checks: the FO1 inventory probe passed transfer/return/cold restore;
the FO2 inventory probe explicitly skipped source-container looting. The FO2
campaign-start probe passed all three premades, cold restore and source
rejection. Simulator captures showed the original HUD and FO2 inventory; the
optional FO2 humanoid outfit remains unresolved. Recovered Natalia's separate
demo reported four kills, two FPS kills and one reload. None of these results
certifies current-main classic combat or full campaign support.
The full Godot 4.8-dev7 runtime gate and `git diff --check` passed for the
classic OpenXR change.

The active priority is TTW and KUPOkinz's unchanged TTWVR 1.2 plugin in
the Filthy Flashlight profile. Root owns M2 script, NVSE, condition and event
coverage. The installed TTWVR.dll passed the isolated x86 xNVSE query and
Load checks with a core listener, no missing interfaces and no refused calls.
It requested the input singleton through Data v4. No console or command
table calls occurred. The authored fixture verifies snapshot input filtering,
version queries, command registration, lookup and fault classification.
PostLoad raised C0000005 inside the plugin. The read target was uncommitted
and overlaps an executable section of the owned FalloutNV.exe preferred
layout. No message completed. The host retired the faulted child.
Providing verified copies of the selected plugin's INI and data file in a
temporary runtime Data tree reproduced the same three phase outcomes.
The private in-memory identity check matched 16 of 16 reference probes.
The read coincides with a direct call to create start-menu elements.
The next owner is the PostLoad engine dependency. Determine what the
listener requires at element creation, including ordering. The call site
alone does not establish the callback contract or its timing. Recheck
all three phases independently. See [architecture.md](architecture.md).
Gameplay native extensions remain disabled. Engine objects, rendering and
physical headset operation remain unverified. Keep all games in scope.

Test-StartMenu.ps1 passed on Windows headless Godot with the TTWVR profile
and standalone New Vegas and Fallout 3. The active official add-on counts
were 14, 9 and 5 respectively. Keyboard, pointer and Escape input exercised the flat
look multiplier, Credits, the local DLC list, Load and cancellation of
New Game. Reloading the Godot scene rebuilt an interactive title. No saved
campaign or native plugin was started. The title background stayed visible
in Settings, Downloads and Load. Settings retained the title font, allowed
music processing and kept buttons inside a 640×360 viewport. Four distinct
menu cue players had source streams. Audible playback, full retail options,
gameplay return, menu script execution and visual equivalence remain open.

The headless XR rig check exercised late head tracking, a forward pointer
hit, a stationary panel during head motion and reacquisition after tracking
loss. The Windows OpenXR simulator with the installed TTWVR profile
accepted controller input for New Game, confirmation and Capital Wasteland.
The intro reached its last frame, the Fallout 3 birth room rendered, and
the first character choice advanced dialogue. Faces and the prompt were
dark. Cell construction stalled projection capture, and source collision,
AI, placed sound and UI errors remain. Physical visibility and controller
clicks remain unverified. Native DLLs were disabled throughout.

In a separate simulator run the OpenNV VR Settings page read the winning
TTWVR profile. Controller input changed UI Scale from 65 to 70 percent
and Turn Speed from 50 to 55. Reopening showed both values. Restoring
the profile returned the panel to its original size and removed the overlay.
New Game reached the intro again. Native settings callbacks and physical
turn calibration remain open.

The opening uses TTW_EnableRadioFix in the native source command route.
RadioContracts checks child-world reception, cache invalidation, cold
restoration and independent quest advancement after conflicting locals.
The conflicting declarations themselves remain unbound.

Windows is the current target. Reference and fallback quest scripts share
the input query resolver, including IsControlPressed with live keyboard and
mouse bindings. The isolated plugin diagnostic has its own key state.
ReferenceScriptContractProbe --owned-mo2-input exercised 505 literal queries
(including 11 enumeration queries), 33 global operands and three nested
GetControl calls across 45 winning scripts. Of 555 unquoted candidate sites,
14 still require local state. Some Wasteland Forts scripts contain conflicting
numeric declarations for a single slot. Preserve that divergence until the
storage semantics are verified. These checks exercise press and release,
not entire scripts, device delivery or live plugin input.

Start-OpenNV leaves the interactive launcher's content selection to the
enabled stack unless explicitly overridden. Direct launch retains its
vanilla default. ReferenceScriptContractProbe --owned-mo2-worldspace takes
the New Vegas installation and portable MO2 profile directory. The selected
Filthy Flashlight profile resolved 23 enabled folders, 28 ordered plugins
and 46 archives with local settings. Both owned probes share the runtime
profile reader used by Start-OpenNV -Mo2Profile. The BSA reader accepts
root members with an absent or NUL-only folder string. Windows Godot
headless startup with this profile and native plugins disabled reached
OPENNV_NATIVE_STACK_READY with 1,572,288 records, 472 activation parents,
55 radio stations and 601 map markers. The C# JIP startup runner processed
two winning game-start scripts, applied three numeric INI writes and
initialized five custom statistics. ReferenceScriptContractProbe
--owned-mo2-startup takes the installation, profile and expected
key:section=value arguments. It verified both terrain distances and the
SpeedTree flag through script and installation readers and retained a later
change across a second stack on the same source. This verifies indexing and
startup state only. The LOD catalog consumes the main distance at construction.
Low-distance rendering, SpeedTree visuals, statistics UI and persistence,
other script runner events and native plugin execution remain unverified.
The 465 worldspace predicates are offline record checks. Direct flat and OpenXR gameplay
with the profile remains unverified. The separate
automatic TTW selection resolved 14 plugins and 36 archives.

GetInWorldspace and GetInCellParam now bind through shared conditions.
ReferenceScriptContractProbe --cell-query-contracts covers script arguments,
placement changes, absent owners and cold restoration. Run --owned-worldspace
with the data directory followed by ordered plugin names. With the ten official
NV masters, six FO3 masters and TaleOfTwoWastelands.esm plus YUPTTW.esm
from D:/TTW/Installed, 465 winning worldspace conditions exercised matching,
different-world and interior cells, including 334 explicit targets. Standalone
FO3 exercised 121 and NV 342 plus two null worldspace arguments. One standalone
DeadMoney.esm:0138bf INFO condition requests an absent run-on reference and
remains refused. These checks use controlled cell inputs. Live event order,
travel between worlds and physical headset behavior remain unverified.

The durable plan covers full base campaigns, all official DLC, TTW, supported
plugins, every gameplay/presentation system, cold saves, physical XR, sustained
performance and independent retail parity. Openings are intermediate gates.
All whole-campaign and physical-XR completion claims remain unaccepted.
