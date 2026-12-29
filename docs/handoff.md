# Handoff, 29 December 2026

Another agent coordinates for a day or more. `plan.md` stays the only plan; this page says how the work is run, what comes next in which order, and what nobody may do.
**While it is in force it goes before `AGENTS.md` and `plan.md` where they differ:** no `codex/` branches, no pull requests, no push, no merge into `main`. Give it to every helper.
Details of each line of work lie in `local/handoff/`, one file each, on the owner's PC only. `local/handoff/older/` is from 26 December and only of use for names in it.

## Read first, in this order

1. `AGENTS.md`, this page, then `plan.md` down to *What done means*, and `docs/architecture.md`.
2. `worlds/docs/story.md`: what we are telling. A first draft; the owner has not agreed to it yet.
3. The file in `local/handoff/` of whatever you start on, whole, before you touch anything of it.

## How the work is run

- **One branch.** Everything is on `codex/opennv-unified`; Filthy Casuals is on `ttwvr-1.3.1` in `D:/code/ttwvr-seated-controls`. While this handoff is in force, work goes on
  `asterisk/next`, cut from that branch, in each of the two repositories, and the two folders themselves are switched to it. Wherever a note says to merge
  `codex/opennv-unified`, take `asterisk/next`. Helpers work in worktrees of their own and are merged into `asterisk/next`. **Nothing is pushed.** The next
  coordinator reads the changes, runs the check and pushes.
- **A step is done** when it was seen working in the running game, by ordinary play, and the log says how. A build that succeeds, a count of records or a fine picture prove nothing.
- **Two lines for the PC.** Whatever opens New Vegas: `bash local/bench/lane.sh <place> <minutes> <command>`. Whatever else is heavy, such as Godot, exports and voices:
  `bash local/bench/lane2.sh <place> <minutes> <command>`. A lower place goes first, 20 minutes at most. One New Vegas and one Godot at a time, side by side is fine. Builds go
  through `local/bench/alone.sh`. Close New Vegas after each run, and only programs you started yourself.
- **The test scripts take the line themselves:** `try.sh`, `session.sh` and the inspector's `go.sh`. Never put one of them inside `lane.sh`: it would wait for itself.
- **`local/` is one folder for everybody**, a worktree does not separate it. So rows 7, 8, 9, 10, 12 and 14 belong to one helper at a time, and nobody starts a second test from a
  folder while one waits or runs there.
- **Shell.** Every `bash` line is for Git Bash, `C:/Program Files/Git/bin/bash.exe`. Plain `bash` typed in PowerShell is another program on this PC, and all paths fail there.
- **The full check**, whenever something in `runtime/`, `contract-tests/`, `tools/` or `scripts/` changed, before a merge counts:
  `bash local/bench/lane2.sh 1 20 bash local/bench/alone.sh powershell -NoProfile -ExecutionPolicy Bypass -File scripts/Test-GodotRuntime.ps1 -Godot '<Godot console>'`; the
  Godot path is in `local/handoff/README.md`, and .NET has to be on the path as it says there. It takes 12 minutes. It passed only if its output has
  `OPENNV_CSHARP_GODOT_GATE_PASS`. Look for that line; do not trust an exit code that went through a pipe.
- **Sources in `local/`** (vault, stop, ring, backpack, pool scene) are not in Git. After each change run `bash local/bench/keep-vault.sh "<what changed>"`, which copies them into
  `worlds/vault` and commits them. Voices, models and the like are not in it: never delete `local/ring/sound`, `local/ring/shapes/*.npz`, `local/vault-model/mod` or
  `pinball/art` of Filthy Casuals.
- **Clean up.** Pictures, films, logs, exports and saves that *your own test* made in *its own test folder* go once they were looked at. Never anything in `Documents/My Games`
  or a Mod Organizer profile, and no worktree or branch you did not make. Less than 1 GB of scratch. Finished things go to `outputs/`, newest version only, then
  renew the gallery as `local/handoff/README.md` says.
- **Films and showcase pictures are always ray traced.** The owner's rule. New Vegas runs in the simulated headset with TTWVR's ray tracing on, and the right eye is the picture;
  how is in `local/handoff/README.md`, *Filming*. With real sound. Test pictures of the flat game stay plain, because they have to show what a player on a monitor sees; never
  call those ray traced, and never call a ray-traced film the flat game. What cannot run beside TTWVR yet gets no showcase film until it can: write that into the log.
- **Code reads like a book.** Clear names, one statement to a line, no crammed lines, nothing built for later, no caches without a measurement. Every change has a check that fails without it.

## Work folders that must stay

These worktrees under `.claude/worktrees/` hold builds, models or a save that Git does not have. Work on those rows there: in the folder, `git switch -c asterisk/<row> asterisk/next`, and
merge back into `asterisk/next`. Remove none of them, and do not start again somewhere else what already lies there.

| Folder | Rows | Holds |
| --- | --- | --- |
| `bespoke-towns` | 1, 2, 3, 11 | The newest exports and builds of Fallout 1 and 2 in `local/worlds`, 732 models of Tactics |
| `interesting-albattani-141faa` | 5, 13 | High Water's built mod, models and test scripts in `local/high-water` |
| `amazing-wing-0e209f` | 6 | What the inspector's rays found, in `local/inspector` |
| `fnv-goodsprings-to-primm-805b87` | 16 | The one save of New Vegas in OpenNV, in `tmp/play/newgame` |

Everything else is done in `D:/code/OpenNV` itself.

## What to do, in this order

Take the first that is not done. Where two do not touch the same files, two helpers may work side by side, never more than the PC's two lines can test.
**Bulk** is work with a clear test: do as much of it as possible. **Taste** is work the owner or the next coordinator has to judge: make a draft, show it, do not build on it.

| # | Work | Kind | Done when | Details |
| --- | --- | --- | --- | --- |
| 1 | Fallout in New Vegas: Vault 13, the cave, Shady Sands | Bulk | One walks from the vault to Shady Sands, everybody stands on the ground, doors open, nothing blocks | `world-builder.md` |
| 2 | The people, talk and quests of those places | Bulk | Each person answers with their own lines; the first quests run from beginning to end | `classic-play.md` |
| 3 | The other towns of Fallout, one by one, 1 and 2 for each | Bulk | The same, town by town, until the game can be finished | both |
| 4 | Tactics: Brahmin Wood, ground and houses, then people, then the mission | Bulk | The mission is played from start to end in New Vegas alone | `tactics-land.md` |
| 5 | The squad's orders as one part without Enclave Commander | Bulk | Follow, wait, go to, guard, attack that, hold fire, crouch, take over; the same part in High Water and in Brahmin Wood | `high-water.md` |
| 6 | The inspector over every land that changed; its faults repaired | Bulk | Its list for that land is empty or each line says why not | `inspector.md` |
| 7 | What is not proven of the vault, the stop and the own room | Bulk | Each line under *Not proven* was tried and says how it went | `long-haul.md` |
| 8 | Rooms at the stop: floor for companions, barracks, mess, paths for walking | Bulk | Companions walk through them and sleep there; the inspector finds nothing | `long-haul.md` |
| 9 | The fighting ring: real keys and gamepad, the door from the vault, the cheat menu | Bulk | A fight that began at the vault's door can be won and lost, and one gets back. A person tries the keys later | `ring.md` |
| 10 | Astr0's Funhouse: first the room at the stop, then pieces, repairs, dark until the last machine runs | Bulk | The three machines that exist repaired one by one in one game; then light and visitors. Then the other machines | `long-haul.md` step 4, `pinball-arcade.md` |
| 11 | Fallout 2: Arroyo, Klamath, then on as in 1 and 2 | Bulk | As above | `world-builder.md`, `classic-play.md` |
| 12 | One package that installs like any mod, for New Vegas alone | Bulk | Installed with Mod Organizer into an empty profile of a test copy, never in `D:/TTWVR`, begun from New | `long-haul.md` |
| 13 | High Water: the opening played through | Taste | From the hurricane to the title without a stop | `high-water.md` |
| 14 | Ten seconds of *House Rules*, then the first hour | Taste | Pictures and a film for the owner | `pool-scene.md`, `long-haul.md` |
| 15 | The headset at 100 percent, through Tale of Two Wastelands | Bulk | Only after 1 to 12. Every feature proven in the simulated headset, then by a person | `filthy-casuals.md` |
| 16 | OpenNV, flat, then in the headset | Rests | Not now | `openv-new-vegas.md`, `openv-fallout3.md` |

Where only a person at the keys or the headset is missing, write "waits for a person" or "waits for row 15" into the log and count the row as done.

Stuck for more than an hour on one thing, or refused twice: write down what was tried, go to the next row.

## What nobody may do

- **Nothing taken from a game leaves the PC**, nor anything built out of one: models, textures, people, voices, maps, plugins, saves, films with the game's sound. Not to GitHub, not to
  any service, not to an online tool. The owner's game folders are only read; the logs that our own test plugins write there are fine.
- **Do not push, publish, release, upload, open or merge pull requests, or write to anybody.** Never push `refs/local-safety/*`.
- **Do not delete for good** what you did not make yourself, and touch none of the owner's saves, installed mods or Mod Organizer
  profiles, the one called `OpenNV` included. Test profiles are copies in a folder of your own. Never `git reset --hard`,
  `git clean`, a bare `git stash`, a forced checkout or a rewritten history.
- **Do not download or install** anything, do not change settings of Windows, Defender or the headset, and do not touch
  `D:/TTWVR`, `D:/TTW` or any file of T4WVR, Kupo or Enclave Commander. `D:/code/ttwvr-seated-controls` is ours.
- No code from OpenMW, no decompiler output, no private name, address or path of the owner in any file or message that is committed. Git's own author
  setting stays as it is.
- No Fallout 4, no Fallout 76. The names are "OpenNV by Filthy Casuals" and "The Long Haul". No real person's or other game's name for our people, and nobody recognizable.
- Never weaken, skip or delete a check to make it pass. Never call something finished that was not seen.
- Mods under `worlds/`, `mods/` and `local/` may place people and things by hand; OpenNV's runtime may not.
- Three files in `runtime/assets/classic/furniture/*.import` show as changed. Leave them, never add them.

## The log

Keep `docs/asterisk-log.md` on `asterisk/next`, newest entry on top, written after each piece of work and before a break: what was done, commit, how it was proven or that it was not,
what is broken now, what was guessed, what files outside Git changed. The next coordinator starts from it.
