---
name: fallout4-to-new-vegas
description: Turn a few outdoor cells and a small quest of the player's own Fallout 4 into files for New Vegas, on the player's PC, and measure them in a private game. Use it for work on Boston, Fallout 4's file formats, its merged collision, or its compiled Papyrus scripts.
---

# Boston in New Vegas

Everything here reads the player's own Fallout 4 and writes only below `local/`, which Git ignores. What comes out is Bethesda's work in another form. It is never shared, uploaded or committed. The result of the measurements is in `docs/plan.md`.

## How to run it

`FALLOUT4_DATA` names the `Data` folder of Fallout 4 if it is not in a usual Steam place. The VR edition will do. `OPENNV_WORLDS` names the folder with the built collision helper.

| Step | Command | Takes |
| --- | --- | --- |
| Convert four cells | `python -B -m worlds.boston.bake pieces 6 -4 7 -3`, and the same with `merged` and `light` | 2 to 4 minutes each |
| Compare drawn and solid shapes | `python -B worlds/inspector/lidar.py local/boston/light/FCBoston.esp FCBostonBlock local/boston/lidar-light --within 24576 -16384 32768 -8192 --domes 3` | 1 minute |
| Find a way on foot | `python -B -m worlds.boston.route local/boston/pieces local/boston/route.json --within 24576 -16384 32768 -8192` | seconds |
| Convert four cells, melded | the line above with `--places local/boston/places.npy`, then `python -B -m worlds.boston.bake melded 6 -4 7 -3 --places local/boston/places.npy` | 1 and 2 minutes |
| Add four more cells on each side | add `--around 4` to the line above, and another `--folder` | Depends on the area |
| Put people into it | `python -B -m worlds.boston.people local/boston/city/melded local/boston/city/folk --guests` | half a minute |
| Convert one Fallout 4 character | `python -B -m worlds.boston.character CompanionPiper <new folder>` | 15 seconds |
| Build the draw counter and the private display | `worlds\boston\draws.cmd local\boston\draws` and `tools\OpenNV.FlatCapture\build.cmd` | seconds |
| Walk the versions in the game | `worlds\boston\walk.cmd local\boston melded light merged pieces` | 4 minutes each, after the queue |
| The same with fewer people | `set FC_BOSTON_CROWDS=30 20 10` before it | 2 minutes more for each |
| Count what the translator takes | `python -B -m worlds.boston.count local/boston/count.json` | seconds |
| Build the quest | `python -B -m worlds.boston.quest local/boston/melded local/boston/hunt` | seconds |
| Walk the melded version in VR | `worlds\boston\vr.cmd local\boston` | 3 minutes, after the queue |
| Film it in VR, with both hands | `worlds\boston\vr.cmd local\boston film` | 4 minutes, after the queue |
| Count the quests that touch settlements | `python -m worlds.boston.settled` | seconds |
| Let New Vegas compile 4,000 translated scripts | `python -B -m worlds.boston.count --write local/boston/all`, then `worlds\boston\compile.cmd local\boston` | 2 and 3 minutes, after the queue |
| Look converted people in the face, near and far | `worlds\boston\face.cmd local\boston\city` | 3 minutes, after the queue |
| Make a character and take it to Boston | `worlds\boston\self.cmd local\boston` | 3 minutes, after the queue |
| Take the same character through other worlds, without Boston files | `worlds\boston\self.cmd <results folder> <journey.json>` | Depends on the journey |
| Play the quest in the game | `worlds\boston\quest.cmd local\boston` | 3 minutes, after the queue |
| Tests without owned files | `python -m unittest worlds.boston.test_boston` | a second |

Game runs start from a real terminal, because Steam is missing in other places. They wait in the shared queue.

The character trial visits the places in order and saves and loads at the last one. A journey file looks like this:

```json
{
  "mods": {"Boston": "path/to/folder"},
  "plugins": ["FCBoston.esp"],
  "places": [
    {"name": "boston", "world": "FCBostonBlock", "at": [27200, -14300, 560]},
    {"name": "megaton", "order": "coc SomeCell"}
  ]
}
```

Mod paths are relative to the journey file. Leave out `mods` and `plugins` if the places need no extra files. Each place needs a different name for its picture and either `world` with `at` or one console `order`.

## What each file does

- `owned.py` reads archives (BA2), the shared geometry (CSG), texts and records. `shapes.py` reads meshes. `solid.py` reads collision. `stuff.py` reads materials and pictures.
- `block.py` gathers what stands in a few cells. `bake.py` makes the mod out of it, with `nv.py` for New Vegas's meshes and collision. `meld.py` makes the melded version.
- `route.py` finds the way. `draws.cpp` counts draws and `meter.py` reads them. `person.py`, `boston_walk.py` and `boston_quest.py` are the trials.
- `around.py` makes the scenery and `distant.py` writes the stand-ins. `paths.py` turns Fallout 4's walking paths into New Vegas's. `people.py` puts people on them. `character.py` turns one of Fallout 4's people into one of New Vegas's.
- `pex.py` reads compiled scripts. `attached.py` reads which scripts hang on a record. `certain.py` leaves out what can never run. `translate.py` writes New Vegas script. `count.py` adds up. `quest.py` builds the treasure hunt.

## What was learned about the files

**Scale and grid.** A unit, the cell of 4,096 units and the order of the turns are the same in both games. Places and land heights carry over as they are.

**Merged pieces.** A cell lists its merged meshes in `XCRI`, with the pieces that went into each. Those meshes hold no triangles. They point into `Fallout4 - Geometry.csg`, which is cut into packed pieces of 65,536 bytes. A piece that is merged must not be placed as well.

**Doubles.** `meshes\lod\` holds stand-ins for far away. Some are placed as ordinary pieces. They lie on top of the real house and have to be left out.

**Collision.** It is a Havok package inside the mesh. One of its lengths is 69.99125 units. A merged collision is cut into sections, each with a search tree.
- A row of corner numbers `a b b b` is not a triangle. It points to a convex piece.
- The points of a convex piece are written in the box of its own leaf in the section's search tree, not in the box of the section. Published notes say otherwise. All 17,331 triangles of the block lie inside their leaves when read this way, and walls stood in the wrong place when not.
- A leaf's box is found by going down the tree. Each node takes the square of a 4-bit number, times a 226th of the width, off each side.

**Materials.** The pictures are named in a material file, not in the mesh. Shine is a picture of its own and goes into the alpha channel of New Vegas's normal map. Colours that come from a ramp are painted into the picture once.

**Fewer triangles.** The light version uses this repository's own `worlds/classic/thin.py`: near by a surface may move 2 cm, in the distant version 20 cm.

**Melding.** Whatever nobody can open, take or push becomes scenery. `meld.py` does four things, once, during the conversion:
- It leaves out what cannot be seen. `route.py --places` lists every place one can come to on foot, by stairs, by a jump or by a fall. Rays go out from the eyes of a player standing there. Triangles that lie close together and face one way are kept or dropped together, and in doubt they stay.
- It puts detail where the eye comes close: a surface may move 1 cm where one can touch it and 10 cm beyond forty metres.
- It lays small pictures on shared sheets of 4,096 pixels. A sheet cannot repeat a picture, so triangles are cut along the repeats. A surface that covers much of a quarter, or that would fall into too many triangles, keeps its own picture.
- Doors, containers, furniture, loose things and switches stay things of their own, in full detail.

**The city in the distance.** Bake adjoining blocks together as one walkable rectangle, with `--places` for the whole walk. `--around N` adds N cells on each side. Every cell has a distant stand-in, ground included. Outside the walkable rectangle those cells have real ground and simpler scenery. A house stays with its own cell even where it crosses a border.

New Vegas has three rules for stand-ins, each seen in the game and two of them traced in its code:
- It draws only the first shape of a distant file, and a shape holds at most 65,535 triangles and as many corners. So every block of four by four cells is one shape. What lies under the sea is left out, because the sea is solid from afar. A block that is still too heavy gets coarser, and loses its smallest loose parts, just until it fits. `about.json` says by how much (`times`).
- It takes a stand-in away when the cell itself is there, but not in the outermost row of the five by five loaded cells. There both are drawn. So the distant ground and sea lie 16 units lower than the real ones.
- Moving the player with `SetPos` does not move the loaded cells along. Use `cow`, or walk.

**Water.** The land carries the flag `0x80` in its `DATA`. Without it New Vegas measures the ground of a cell from the middle of that cell's own heights, and cuts holes into the harbour. A water level that is a multiple of 8 leaves cells dry where the ground lies exactly on it, so `afloat` in `block.py` raises such a level by one.

**Fading corners.** Only surfaces that Fallout 4 marks for it fade with the alpha of their corners. Where a surface takes its colours from a ramp, the red of a corner picks the row of the ramp. It does not darken anything.

**Asking about a pixel.** `pixel.py` asks the game which draws touched a pixel, in which order, and out of which file they came.

Keep `LODSettings` with the plugin and archive. `--no-cutouts` leaves out distant surfaces with holes, such as fences. `about.json` counts stand-ins by file and triangles by cell (`loaded` includes ground and the near models; `stand_in` includes ground too).
Its `geometry` totals count bytes, triangles and corners written for near shapes, far shapes, stand-ins and solid bodies. Bytes are uncompressed NIF block payloads, including each shape's properties and each body's collision tree, excluding shared nodes and file headers. Each model file counts once even when many references use it.

**Walking paths.** Fallout 4 keeps them like New Vegas does, one mesh a cell, with its own numbers for the links. Ledges that only Fallout 4's people can jump become edges. `paths.parts` says which triangles can be reached from each other. Place people only on the largest part.

**People.** `people.py` clones New Vegas's townspeople, who keep their looks and get our clothes, manners and routine. Its scene is made by hand: who stands at the fire, who talks, who sweeps, who walks which round. Where Fallout 4 has a spot to lean, sit or work in the street, somebody uses it.

**Fallout 4's own characters.** Nothing is modelled. What the files give:
- Everybody with a name has a finished face below `facegendata`, with hair, eyes, mouth and beard as shapes of their own. Each shape has the name of its head part's record, and that says what it is.
- The movements of a face are the same kind of file in both games (`FRTRI003`). Fallout 4 has about fifty small ones, such as an open jaw or one raised brow. New Vegas wants sounds and moods. `SPEAKS` in `character.py` mixes the one out of the other.
- New Vegas moves a face only when the player is near, somewhere between two and three and a half metres, and then it uses a part of the skin's data that it ignores before: the way back to the head's own place. With zeros there, the face was right at four metres and gone at two. Look at a converted person up close (`face.cmd`), never only from afar.
- The game's own faces name all 38 moods and sounds and all 8 glances in the file that moves them, also those that move nothing. Ours do the same.
- A finished face sometimes has a few points more than the file that moves it. They are matched by their place in the picture.
- The two skeletons are nearly the same size. Each bone has a partner, and every point goes along with the bones that hold it. Soles stay level. Cloth that swings in Fallout 4 follows the hips and legs.
- Most shapes are measured from the head, some hats from the floor. The bones of the shape tell which.
- A hat hides the hair in its slot. Each triangle of the hair knows its slot.
- Skin in the clothes takes its tone from the neck of the painted face.
- The character gets a race with one member, as `worlds/cast` does it for our own people, so the head can talk. Clothes and hands are one garment.

**The arrival.** `cow` puts the player into the air before the block is loaded. If he falls to his death there, the game goes back to its title, because the private game has no save. It keeps his place and answers on, so it looks as if he only stood still. The trials switch the harm of a fall off.

**Scripts.** A compiled script tells its functions step by step. Papyrus's compiler only ever jumps over a branch or back to the head of a loop, so `if` and `while` can be read back. Values that were set in the editor lie in the record (`VMAD`), not in the script.

## How the translator works

One Papyrus function on one thing becomes one text file, which xNVSE and JIP LN compile while the game runs. A function is taken whole or refused with a reason. Whoever needs a refused function is refused too.

- `certain.py` first fills in what is known: what the editor set, and what a call hands over. Most of a default script asks about lists that nobody filled. Those parts fall away, and often the only thing New Vegas cannot do lies there.
- What a script keeps lies on the thing that it hangs on, as JIP's kept values. The name is `fcb_<script that declares it>_<value>`. So another script finds it with nothing but the thing in hand. `given` lays down there, once in a game, what Fallout 4's editor had set.
- A script that another one speaks to is written a second time, for whatever thing comes: its files begin with `Any_`, and the thing is their first argument.
- Papyrus gives nothing if a thing does not carry the script that it is taken for. The mark `fcb_is_<script>` answers that.
- States become a number, the same in every script of a line, and one small file that asks for it.
- A timer becomes `CallAfterSeconds` with a turn number. A timer that was stopped or set again has another turn by then, and stays still.
- A negative number among several arguments has to stand in brackets. Otherwise it is taken away from the one before it.
- New Vegas has no event for reading a note, no picking of things while the game runs, and no stage that is set when a quest stops.

It refuses waits, parallel calls, dialogue scenes, settlements, and structs.

The first runs in the game taught four things that no test outside it shows:

- A script in `NVSE/plugins/scripts` is one piece. One order that the game does not know, and nothing in it runs, without a word. The trial now asks the game about each line first.
- `SetOnNoteAddedEventHandler` takes a script and 1 or 0, and no note. The script gets every note and has to look itself.
- `SetOnQuestStageEventHandler` only calls a script that takes the quest and the stage.
- What is set at the main menu is gone once a game begins. So the start script is an `ln_` file, which runs at every loaded game.

`set FC_BOSTON_ASK=1` before `quest.cmd` keeps a game open for five minutes after a failure. A script in `walks/ask.txt` is answered in `walks/told.txt`.

`compile.cmd` lets New Vegas itself compile a random part of the result. What it taught: an order goes only to a name, so what was looked up gets a name first. Nobody cannot be kept as a thing, so the kept value is erased. An empty list is not 0. That a script compiles says that the game understands it, not that it does the same as before.

To translate another quest, give `quest.py` its number and fill in `CAST`: which New Vegas thing stands in each place of the quest.

## The private game's display

The private display hands out 60 pictures a second at most, unless `FC_UNPACED` is set and the display is newer than 31 December 2026. A copy that was built earlier does not know the switch. A median of 17 ms in every view is the sign for it. The trials copy the fresh build into their own game.

## The VR edition

`boston_vr.py` runs the block in TTWVR with a simulated headset and ray tracing. Everything lies in a throwaway folder, and the renderer
comes out of the player's own archive. The installed VR edition is not touched. Five things had to be learned:

- **Arrive first, then save and load.** The headset shows only the world that a save was loaded in.
- **The picture can stand still while every counter runs on.** TTWVR's finished picture does not reach the simulated headset more than once.
  Our own controls module copies each one. The trial turns the player round and refuses its own numbers if both pictures look the same.
- **The headset turns the player.** The game's own order to turn him does nothing in VR. The trial uses the right stick, as a player does.
- **The map comes along.** Fallout 4 keeps its map the same way as New Vegas, only without a border. `bake.chart` cuts it to fit, and the game
  puts the player on it.
- **Hands that move like a person's** come from the VR test kit's `human.py`. It refuses a motion that is too fast, too far or too stiff.

The ray tracing has room for a fixed number of triangles. In this block its log says that it left meshes out, so some things cast no traced
shadow. The distance at which that shows is not measured.

## Whose shoulders this stands on

No code was copied. The readers were written here from descriptions of the formats, and checked against the player's own files.

| Source | License | What it was used for |
| --- | --- | --- |
| [ByroRedux](https://github.com/matiaszanolli/ByroRedux) | MIT | Description of the shared geometry, names of the blocks |
| [HKLib](https://github.com/The12thAvenger/HKLib) | MIT | Names and order of Havok's fields |
| [fo4docs](https://github.com/julianthomas04/fo4docs) | CC BY-SA | Description of Havok collision, read only |
| [previsibine-generator](https://github.com/jthoward64/previsibine-generator) | GPL-3 | Description of merged collision, read only |
| [Offline-Grass-Compiler](https://github.com/SulfurNitride/Offline-Grass-Compiler) | none given | Facts about merged collision, one of them corrected here |
| [PyNifly](https://github.com/BadDogSkyrim/PyNifly) | GPL-3 | Read only, for the kinds of mesh blocks |
| Champollion, Caprica, PapyrusDotNet | various | Known, for learning only. The script reader follows the published layout of `.pex` 3.9 |
