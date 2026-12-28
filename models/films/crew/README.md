# The film crew's guide

The short films of Fallout and Fallout 2 are staged in OpenNV as real 3D scenes. The original keeps its sound, subtitles, fades and length;
our scene supplies the picture (`runtime/src/Campaigns/Classic/Films`). Your job is to make your films hold up beside the original, and beat it.

**Ours, not a tracing.** Same story beats, same mood, light and camera feel, our own models and designs. Never copy pictures, textures or
measurements out of the originals or any game file into tracked files. The originals here are for looking at only.

- `local/films/original/<1|2>-<film>/NNN.jpg`: the original, one picture a second (001 is second 0); `sheet-N.jpg` the overview; `sound.wav` its sound.
- `local/films/storyboard.md`: what happens when.
- `bash local/films/crew/build.sh`: builds the game (about 1 minute; only one build runs at a time; "0 Error(s)" or it failed). While
  `local/films/crew/FROZEN` exists do not edit source files.
- `bash local/films/crew/look.sh <1|2> <film> [film…]`: shows your films in the game and waits for it (run it in the background, it can take 5 to 40 minutes,
  the PC is shared). `IMPORT=1` before it when you changed a .glb. Then look at `local/films/ours/<1|2>-<film>/pair-N.jpg` (original left, ours right) and the
  single pictures in full size. Never start Godot in any other way. Do not queue a second look while one of yours is waiting; put several films in one.
- **Fast way:** `bash local/films/crew/still.sh <1|2> <film> <second,second,…>`: jumps straight to these seconds and lays each beside the original
  (`local/films/ours/stills/<film>-SSS.S.jpg`). About half a minute once it is our turn. Use this while you work, and `look.sh` only at the end.

How to work: look at the pairs, write down the ten worst differences in the order in which a viewer would notice them (framing, light and shadow
direction, contrast, colour, faces and eyes, what the scene lacks, particles and haze, movement, timing against the sound), fix all of them in one go, build,
look again. Think like a director of photography: one strong motivated light, real black, a rim to cut the figure out, haze where a beam goes through,
something small that moves in every shot. Three to six rounds per film. Stop when somebody who does not know which is which would pick ours.

Code reads like a book: short plain sentences, named constants, no crammed one-liners, no tricks that need explaining, no dead code. Shared helpers
(`ClassicFilmLight`, `ClassicCutFilm`, `ClassicFilmLand`) belong to everybody: add to them, never change what is there. New Godot resources are held
with `NativeHold.Keep`. Models and people of a film may be improved: film props come from `local/film-models/*.py` and `local/people-models/film_*.py`
(copy a builder into your own folder `local/crew-models/<you>/` before you change it; Blender: `"D:\SteamLibrary\steamapps\common\Blender\blender.exe" -b -t 3 --python …`),
finished to `runtime/assets/classic/props/film_*.glb` and `art/classic/films/*.blend` (under 20 MB: `local/bench/new/pack.py`).
People are described in `runtime/config/classic-cast-v1.json`: change only the rows of your own films' people, with single small edits, since others edit
the file too; the whole game uses these people, so whatever you improve there is seen everywhere.

Not allowed: committing, pushing, changing git state, touching other people's films or processes, leaving pictures outside `local/`.

Since 16:20: the game loads our own models only as Godot has imported them (as the finished game does), no longer raw. Every start through local/bench/godot1 imports what has changed first, so IMPORT=1 is not needed any more.
