# Making a finished gun loadable by hand

All 94 old weapons have finished models (Python drawings run in Blender by `kit.py`). Nine pistols can already be loaded by hand in VR. You make the guns of ONE file loadable. You split off the pieces that move, make sure nothing is missing behind them, and write down how the gun is worked. How the game uses it: `D:/code/OpenNV/runtime/src/Campaigns/Classic/Native/ClassicWorkedGun.cs` (rules) and `ClassicGunInHands.cs` (drawing). Worked examples: `guns/b_pistols.py` (search `g.piece(` and `g.handling`).

You may write only your own `guns/<file>.py` and your own `out/<file>/`, `sheets/`. No git, nothing in `runtime/`, no edits to kit.py/handling.py/other files, and never start Godot or a game (so not `make.sh`, which does; use `build.sh`).

## Pieces
`with g.piece('magazine'):` around drawing calls makes everything drawn inside a mesh of its own, lying where it rests. A drawing call inside a list or a shared function works too. Everything outside stays the body. Names (exactly these, lower case, each once per gun):
- feed piece, one of: `magazine`, `drum`, `box` (belt box), `cell`, `needles`, `tank`, `shell`, `round`, `clip`, `loader`, `rocket`
- work piece, one of: `bolt`, `slide`, `pump`, `lever`, `barrel` (break action), `cylinder`, `cover`
- `trigger` (every gun; it needs its own piece and must reach up into the body)
- `round` additionally: the top cartridge in the mouth of a magazine that goes in from outside (skip for cells, tanks and drums, and where it could never be seen)
Move ALL detail that belongs to a piece with it: ribs, base plates, lettering, screws, the red stripe on a cell. Nothing of it may stay floating on the body, and nothing of the body may leave with it.

## What must be behind and inside
When the piece moves or is gone the player looks into the gun. So:
- a magazine or cell is whole: it has a top part that reaches about 25-45 mm up into the gun, with feed lips or contacts, not an open end; the well is a real pocket: dark inside walls and an end, no view through the gun, no missing faces (cut with slab holes, or draw frame walls round it; a `gun_dark` box set just inside is fine as a lining).
- behind a slide, bolt, cover or barrel that moves there is something: a dark chamber, the barrel, the bolt face. A bolt has a body that reaches into the receiver so no gap opens. If the gun has an ejection port, the bolt closes it at rest and opens it when drawn.
- a removed piece must not have been the only thing holding up another.
- the shape at rest must stay what it was: MATCH may not fall by more than .005.
- clearance: the piece moves along its way without cutting visibly through the body (it may brush hidden lining).

## g.handling
In the page coordinates you draw in (same as `at`), z in MILLIMETRES towards the viewer. No `origin` key: the kit works tilt, scale and warps out itself. For guns with `left=True` the muzzle points left, so backwards is +x.
```
g.handling = dict(
  feed=dict(kind='magazine', piece='magazine', way=(dx, dy[, dz]), grab=(x, y[, z])),   # way: from home to fully out, 60-160 mm of real length (max 400); grab: where the free hand holds it
  work=dict(piece='bolt', way=(dx, dy[, dz]), grab=(x, y, z), springs=True, stays=True, chambers=True),
  trigger=dict(pivot=(x, y), turn=14),    # degrees pulled back, 10-18
  round=True,                             # only if there is a 'round' piece besides the feed piece
  port=(x, y, z))                         # where empties come out, if any
```
- `kind='magazine'`: goes in whole and fills the gun. Cells, tanks, drums and belt boxes are this kind too. `pull=True` if there is no catch and the hand draws it out (cells, tanks, boxes). `kind='rounds'`: goes in `each` at a time (shells, single cartridges, clips of 5 with piece `clip`, rockets); the feed piece then is drawn where it lies when home (hidden in the gun at rest, only seen in the hand).
- `open=True` on the feed: the gun must be open before anything goes in (break actions, bolt rifles loaded from above).
- work flags. Self-loading guns: springs, chambers, and stays if the real one locks open on empty. Bolt, lever and pump guns: `chambers=True` only (the hand brings it back AND forward). Break actions, cylinders, covers: none of the three (a catch opens them, the hand closes them); give `degrees`, `pivot=(x,y,z)`, `axis=(1,0,0)` along the barrel / `(0,0,1)` for a break action (axis in game space: X muzzle, Y up, Z right; positive about Z turns the muzzle UP, so a barrel that drops has negative degrees), with `way` the path of the hand from closed to open.
- Bolt handle that turns up first: `lift=<degrees>` with `pivot=(x,y,z)` on the bolt's own axis and way straight back. Sign: turning about X from Y towards Z is positive; a handle on the right side (+Z) that goes up needs a negative number. Look at the picture.
- guns with no moving action at all (many energy weapons): leave `work` out.
- way of the work: real travel, 30-90 mm; grab: on the part a left hand can really get at. The right hand holds the grip and the left does everything, so choose the handle, side or top accordingly; add a small charging handle on the left or on top if the only one is out of reach.
- `name='charging handle'` in work if the guide should call it something else than the piece name (only if the thing at grab is that).
Real guns are the guide (FN FAL: handle on the left; Thompson: bolt on top or right; H&K G11: magazine slides in along the top; P90: magazine on top, lifted off upwards at the back; M60 and miniguns: box or drum). Fallout's own ammunition: what it takes and how many is in `out/<file>/<name>.json` only as pid; use sense: small energy cell = a cell the size of a matchbox to a cigarette packet, microfusion cell = a yellow-black cylinder or block about 60-90 mm.

## Loop
- `bash D:/code/OpenNV/local/weapon-models/film/build.sh <file> name1,name2` builds (20-60 s, may wait for a slot; prints MATCH or the error line).
- `bash D:/code/OpenNV/local/weapon-models/film/parts.sh <file> name1,name2` then draws `sheets/parts-<name1>.png` and lists the pieces. For each gun: at rest, worked, feed half out, and without the feed seen from below. One or two long guns at a time so the picture stays readable. Open it with Read, be hard on it: holes, open ends, floating leftovers, a piece sliding the wrong way, hinges in the wrong place, a cell too big for its well. Mend and repeat, usually 2-4 rounds a gun. Do several guns at once.
- Never more than one of these commands at a time, each under 2 minutes; no other heavy work. Others are using the PC.
- Copy your file to `out/<file>/before.py` first, so that you can compare. The MATCH numbers before are in `out/<file>/<name>.json` ("match").
- Moving pieces need their shading done apart, or dark patches or holes show when they move: if your file has a class with its own `shade` that drops buried faces, make it treat each piece by itself (see how `Shot.shade` in b_pistols.py does).

## Report
One line a gun: pieces, kind of feed and work, MATCH before and after, triangles, and honestly what is still weak. Say what you could not check. Do not claim anything about the game: that is tested afterwards.
