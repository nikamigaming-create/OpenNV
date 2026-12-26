# Handoff, 26 December 2026

Work stopped here at the owner's word. `plan.md` stays the only plan; this page says where the
hands were and what to do next. Delete it when its list is done.

## Where things are

- Branch `codex/opennv-unified` holds everything that is safe. `main` is older. Pull request 366 is a draft.
- The full gate passed at `b94cccb5` on 26 December 2026, start menus and rooms included. It proves that things
  build, load and keep their contracts. It does not judge how the new land looks.
- After new models come in, the first gate run may fail while it imports their pictures. Run it again before looking for a fault.
- The one Windows build (`tmp/development-runtime/windows/OpenNV.exe`) is from 24 December. None of
  the later work is in it.
- Notes of each helper lie in `local/handoff/`, one file each, with files, faults and next step.
  They are on this PC only.

## Rules for whoever goes on

- The first job is the worlds of Fallout, Fallout 2 and Tactics: the original's layout and mood, the finish of
  Fallout 3 and New Vegas, no floor squares, every square judged by somebody who did not build it.
- Talking heads are made by the owner's other bot in `local/head-studio`. Make none, and touch nothing there.
  Finished ones are in its `game` folder: put them into the game, light them, make them talk.
- Show the owner pictures early, faults included. Look at each one yourself first.
- One Godot of ours at a time, and only while holding the turn:
  `D:/code/ttwvr-seated-controls/tools/turn.py take opennv --minutes 15`, then `give opennv`.
- Never commit retail pictures, sounds or models. `local/` holds many; it is ignored by Git.
- Do not touch the worktree `classic-land-export`. Its uncommitted cast file and exporter belong to T4WVR.

## Do next, in this order

1. Read `local/handoff/`. Park nothing new until the pictures below have been looked at.
2. Work queue: jobs are parked as `local/bench/queue/*.held`. Rename one to `.sh`, delete
   `local/bench/queue/stop`, run `bash local/bench/queue2.sh`. It takes the turn by itself.
   Order: `11w-one-forms` (Fallout land), `11w-two-first`, `11w-two-next`, `11w-two-wide` (Fallout 2 land),
   `10b4-towns1` (towns), `13a-gate`. Delete `11x-one-kit`.
3. Read each run's log for `SHADER ERROR` first. The new ground, wire and Tactics shaders have never been
   compiled by the engine.
4. Fly-over film (`local/bench/flight12.sh`): the camera works. It draws about three pictures a second, so film
   one or two towns at a time. The haze is far too thick from 3 km up: dust lies near the ground, so its
   density should fall with the camera's height (`ClassicCountrySky.Haze`, called from `ClassicCountry.Look`).
5. Raising a real town takes 10 to 25 s and 3,400 to 10,900 nodes on a busy PC. That decides whether
   far towns can be the real ones.
6. Finish the models that are half made: Brotherhood bunker and Shady Sands (`a7097.md`), white deathclaws
   (`a83e0.md`), Tactics props (`a9d0c.md`), Tactics robots (`ae92a.md`).
7. Tactics, three branches that are not merged:
   - interface, `worktree-agent-a3da0b83ce03a6dbb`: merge `024c6282`. The tip does not build.
   - scenery, `worktree-agent-a8ff0ac31e89f0675`: `a12fb807` built. The tip has not been built.
   - fighting rules, `worktree-agent-a311cf85590d9657d`: do NOT merge `7e5610ff` yet. With it mission 2 is lost
     for want of ammunition; without it that mission was won.
8. Films: `cathexp`, `elder`, `vsuit`, `timeout`, both intros and the credits still need a last look.
9. Shared content: schemas and samples are up to date. Run the parked `14s-*` jobs, then `check`. See `shared-content.md`.
10. Gate, push, make pull request 366 ready, merge into `main`, remove the merged branches, then make the one
    Windows build again and try it.

## Known faults seen in the last pictures

- Fallout's soil no longer shows squares in the Junktown view that was checked, but strips of light paving
  still end hard in Adytum's gardens, at the Cathedral and inside the Hub's casino.
- Walls that have no model are the original's picture stretched large: Junktown's car wall and the wrecked
  aeroplane. They look blurred, some with raw blue dots. They need models.
- Rooms: chairs without legs float at the Hub, and grey spikes of a cave wall stand in a room there.
- Far towns are simplified boxes, and Arroyo's far floor is pink.
