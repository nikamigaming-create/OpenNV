# OpenNV agent contract

OpenNV is a clean, first-party C# and Godot/OpenXR reimplementation that reads
a user-owned Fallout installation directly. Every task starts by reading
`docs/plan.md` and `docs/architecture.md`.
`docs/plan.md` is the only plan and status page.

## Product objective

- Reproduce Fallout: New Vegas, Fallout 3, Tale of Two Wastelands, and supported
  plugin behavior from the complete winning ESM/ESP and loose/BSA data graph.
- Treat every loaded object, state transition, event, audio voice, UI element,
  draw, frame, and final pixel as part of the parity denominator.
- Use ordinary player input, authoritative gameplay state, and persistent saves.
  A capture-only scene or selected checklist is not game support.
- Keep one product path: owned files -> C# readers and runtime owners -> Godot.
  In-process indexes and decoded-resource reuse are expected; transformed retail
  assets are never a persistent launch input.

## Non-negotiable boundaries

- Retail ESM/BSA/NIF/DDS files are read-only inputs. Never commit, package,
  upload, or distribute Bethesda assets, saves, executables, or derivatives.
- OpenNV does not depend on OpenMW source or runtime. Reverse-engineering output
  must be reduced to implementation-neutral contracts; never paste decompiler
  output into OpenNV.
- C# owns formats, records, world state, gameplay, telemetry, and persistence.
  Godot owns presentation, input adaptation, and OpenXR integration.
- Flat and OpenXR share authoritative gameplay and save state. VR is a
  first-class product mode, not a later camera patch.
- Never hand-place named actors or props, create proxy or metadata-only actors,
  hide divergence with presentation, or add location-specific success paths.
- Remove artificial format and runtime restrictions when owned records disprove
  them. Implement the general engine behavior and add corpus-backed proof.
- Unknown binary layouts, unsupported behavior, missing runtime entities, and
  telemetry loss fail closed and remain visible as divergence.

## Development workflow

- Work on a `codex/` feature branch based on current `origin/main`. Preserve
  unrelated user work if the tree is not clean.
- Publish completed work through a checked pull request, merge it into `main`,
  and verify local `main` equals `origin/main` with no outstanding task PRs.
  Start the next work block on a fresh feature branch.
- Select the next telemetry-proven divergence, trace it to source records and
  runtime ownership, implement the general capability, and add synthetic plus
  owned-data proof.
- Update `docs/plan.md` whenever the verified state or next owner
  changes. Do not leave task history or obsolete priorities in this file.
- Never claim campaign, cell, actor, rendering, or parity completion from record
  counts, identity, transport, or a visually plausible frame.
- Keep frame recording off during ordinary development, builds and headless
  checks. Turn it on only for a specific visual check and turn it off when that
  check ends. Temporary frames must be deleted in cleanup/finally paths after
  inspection or export, including failed runs; keep only requested deliverables
  or selected diagnostics still needed for an active investigation. Do not
  accumulate recording sessions, proof archives or duplicate generated caches.

## Private flat New Vegas runs

- For scripted batches, live inspection, and bounded capture without taking
  the user's display, read [the project skill](skills/fnv-headless/SKILL.md).
  The launcher is in `tools/OpenNV.FlatCapture`. Run its preflight before
  a new capture session. Keep the private game directory and media local.
- Distinguish an observed session, a diagnostic setup, and ordinary gameplay
  in all results. Never switch to the private desktop or send desktop input.

## Retail comparison boundary

- Retail FNV is WOW64/x86. Private live observation uses the Win32 Ghidrust MCP
  in observe mode. Private addresses, binaries, and captures are never public
  repository inputs.
- The diagnostic input bridge may duplicate timestamped user input into both
  games. Retail measurements may be compared with OpenNV but never become
  OpenNV gameplay authority.
- Exact canonical bytes, semantic fields, event order, frame timing, audio, UI,
  and final pixels are independent evidence lanes. Every lane must agree for a
  parity claim.

## Required gate

Before pushing a runtime or claim change, run the selected owned-data audit and:

```powershell
.\scripts\Test-GodotRuntime.ps1 -Godot 'D:\code\gd\Godot_v4.8-dev7_mono_win64\Godot_v4.8-dev7_mono_win64_console.exe'
git diff --check
```

The gate covers Release and Debug C# builds, formatting and analyzers, contract
probes, launcher tests, and native Godot project loading. Matched retail/OpenNV
evidence is additionally required before any parity claim.

## User storage direction - 15 November 2026

This direction supersedes earlier requirements to archive historical local
screenshots, recordings, logs, test runs, or KEEP-marked proof. The user wants
greenfield development with source and a way to produce new builds/evidence.

- Preserve canonical source, Git history and uncommitted work, build/dependency
  and import recipes, unique authored assets, required owned inputs, personal
  settings/saves, and the project's current runnable build slots.
- Historical logs, screenshots, recordings, test-run snapshots, superseded
  generated exports and compiler intermediates are disposable. Do not create
  dated build copies or automatically pin/archive every test run.
- Bound each capture before starting. Inspect the necessary result, then delete
  generated scratch/media/logs in cleanup/finally paths, including failed runs.
  Keep raw test scratch below 1 GB and return it near zero after the task.
- Use fixed current output directories. Replace superseded output rather than
  accumulating versions. Retain extra evidence only when the user requests it.
- A retired capture/log is unavailable evidence. Reproduce it before making a
  new acceptance claim; stale document links are not proof that it still exists.
- Do not classify personal app/chat history, unique authored media, or saves as
  disposable project logs. Preserve unique source before retiring old checkouts
  and use the owning worktree tool when applicable.
