# Making our own models of the old Fallout weapons

Goal: every weapon of Fallout 1/2 as our own 3D model, looking like the 1998 inventory picture but at the quality of a present-day AAA game. The owner's words: "look just like the originals with the scrapes and the scuffs and everything", and an earlier complaint: "missing a lot of little buttons and stuff on the side of the guns".

You write one file: `D:/code/OpenNV/local/weapon-models/guns/<your group>.py`. It is Python run inside Blender by `kit.py` (read `kit.py` fully first: class `Gun`, `curve`, and `guns/a_worst.py` for worked examples: bozar, g11/g11e, jackhammer, tommy_gun, gauss_pistol, wrench). `made`, `Gun`, `curve`, `math` are already there. Do not edit kit.py, the shader, configs, other groups' files, or anything in the repository; if a tool lacks something, define a helper in your own file. No git commands. Use no other scratch folders than `D:/code/OpenNV/local/weapon-models/originals/<your group>/`.

## Picture coordinates
The original picture is `D:/code/OpenNV/local/weapon-models/originals/o<pid>.png` (tiny). `Gun(name, pid, real, grip, left, tilt, blade)`: the picture is centred and enlarged by `min(620/w, 380/h)` on a 640x400 page; all your coordinates are on that page (x right, y down). Make yourself that page as a big view with a grid, e.g.
`ffmpeg -nostdin -v error -y -f lavfi -i color=c=0x9a9c94:s=1280x800 -i o8.png -filter_complex "[1]scale=1240:760:force_original_aspect_ratio=decrease:flags=neighbor,eq=gamma=1.5:contrast=1.1[a];[0][a]overlay=(W-w)/2:(H-h)/2,drawgrid=w=100:h=100:color=red@0.4" -frames:v 1 view.png`
(there one grid square is 50 page units; halve the pixel positions). Look at it with Read.
- `real`: the weapon's true length in metres along the picture's width (pistol about .22-.3, SMG .4-.6, rifles .9-1.15, minigun about 1.0, spear 1.7).
- `grip`: the page point where the right hand's palm closes on it (top third of the pistol grip or stock wrist; for a blade, club or hammer the middle of where the right hand holds the handle).
- `left=True` when the muzzle points left in the picture. `tilt`: degrees anticlockwise (as seen on the page) to turn the drawing so that the barrel comes out level. If the muzzle points left and lies lower than the rear, the sign flips; check in the 3/4 views of the sheet that the weapon ends level.
- `blade=True` for knives, clubs, hammers, bats: tilt such that business end points along the barrel direction (right, or left with left=True).
- z is the thickness direction in metres, symmetrical about 0. Real thickness: pistol slide about .028 wide, rifle receiver .04-.05, stocks .045.

## Materials
Names in `palette.json`: gun_black gun_blue (blued steel) gun_grey gun_plate gun_dark (recesses) gun_olive gun_green gun_tan gun_red gun_yellow gun_white gun_bluepaint gun_rust are coated metal; gun_steel gun_bright gun_chrome gun_brass gun_copper gun_gold blade are bare metal; gun_wood gun_wood_dark gun_wood_pale; gun_plastic gun_rubber gun_grip gun_stone; gun_leather gun_cloth gun_tape; lights gun_glow (green) gun_lamp (red) gun_amber gun_bluelight gun_whitelight; gun_glass (dark lens).
The game's shader already adds scratches, worn edges, grime, rust, wood grain, and shades each part after the picture. So pick for every part the material whose colour is nearest the picture. Bevelled edges get the edge wear: bevel nearly every slab (.0006-.003; larger on stocks and grips so they look round), never leave bare square corners.

## What good looks like
1. The outline matches the picture (`MATCH` printed; aim for .88+, thin things lower) and every feature that can be made out in the picture is there as real geometry: buttons, dials, vents, screws, pins, sights with a rear and front blade, ejection port, bolt, charging handle, magazine with ribs and base plate, trigger and full trigger guard, barrel rings, muzzle hole (dark disc set in the end), cables, wrapping, lettering (`g.text`).
2. Where the picture is too coarse, know the real thing (a 10mm pistol, an FN FAL, a Thompson, a P90, a Desert Eagle...) and add the parts that would be there, 25-60 parts for a gun. The original Fallout design rules over the real gun.
3. No floating or detached parts: posts, triggers, guards, scope rings must run into what holds them. Nothing poking out of nowhere. No missing back side.
4. Round things are round: use `curve(...)` for organic outlines (grips, stocks, blades), `round` with enough rings to give barrels steps and lips. Grips and wooden stocks need big bevels or be built of two or three stacked slabs so they are rounded, not planks. Blades need a real edge: e.g. a slab with a wide bevel, or your own bmesh with a ridge.
5. 5,000-25,000 triangles. Weapons that are variants of each other (extended magazine, scope, night sight, speed loader) share one function in your file with the difference added.

## Working loop
`bash D:/code/OpenNV/local/weapon-models/make.sh <group> name1,name2` (Git Bash; about 20-40 s; may wait for a slot since others run it too). It writes `sheets/<name>.jpg`: top left the original, top right ours from the same side, then two close views, then 3/4 front and the far side. Read the sheet, be hard on it, fix and repeat until it would pass as an asset in a present-day game and is plainly the same weapon as the picture. Expect 3-5 rounds each. A Python error shows as `Error`/`line N`.
If the shader's result is wrong in a way geometry or material choice can't mend, note it in your report rather than changing it.

## Report
Short: per weapon name, pid, MATCH, triangles, and honestly what is still weak. Model names are given in your task; keep them exactly.

## Changed at 23:00, 23 December
Until now the sheets drew every material as coated metal by mistake. That is mended: bare metal, wood, cloth/leather and plastic/rubber now each have their own surface. Redraw your finished weapons without rebuilding them: `DRAW=1 bash D:/code/OpenNV/local/weapon-models/make.sh <group>` (add names for a few), look at them again, and put right any material you chose to get round the fault. `sheets/tommy_gun.jpg` shows the standard to reach.

The kit now bakes and joins parts in one go and shades in bulk, so a gun with hundreds of parts builds in seconds. Keep to the triangle limit all the same: count is printed on the MATCH line.
