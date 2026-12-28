# Weapons and VR hand loading: handover

Written 24 December 2026 by the side chat "btw: Object browser" for "Greenfield project completion".
Read BRIEF.md for how a weapon is modelled. This page covers what is left.

## What works
- 94 models of our own for 98 weapons of Fallout and Fallout 2.
- Nine pistols are loaded by hand in VR in both games: pistol_10mm, desert_eagle(+_ext), magnum_44(+_speed), mauser, pistol_14mm, pistol_223, zip_gun. Four of them are not in Fallout 1.
- Tracked arms keep to a person's joints in every game.
- All proof is by a scripted pair of controllers. Nobody has tried it in a headset.

## Where things are
- `ClassicWorkedGun.cs`: the rules, one gun as steps (Eject, TakeSpare, Insert, Work, LetGo, Open, Close). No engine in it.
- `ClassicGunInHands.cs`, `.Holds.cs`: guide, spare magazine, how the left hand takes hold, spacing of the two controllers (12 cm at least).
- `ClassicPlayerController.Guns.cs`: input and rounds. The inventory's own count stays the authority.
- `NativeXrArm.Joints.cs`: joint limits and elbow. `NativeXrGrasp.cs`: fingers close on the real surface.
- `runtime/config/classic-gun-handling-v1.json`: one row for each gun, written by `handling.py`. `seats.json` holds where each lies in the hand.
- Tests: `NativeXrJointCheck` (arms), `ClassicGunHandsAudit` (loading).

## Adding a gun
1. In `guns/*.py`, name the moving pieces (magazine, slide, bolt, cylinder, trigger, round). See `b_pistols.py` and `film/parts.py`.
2. Build with `film/build.sh`. `names.py` then removes Blender's `.001` from part names; without that the pieces are not found.
3. Add the row in `handling.py`, run it with `runtime/` as its argument, import in Godot.
4. Best seat in the hand: run `robot/hands.sh` with PICS=seat, put the numbers in `seats.json`, run `handling.py` again.
5. `robot/hands.sh fallout-2 <gun> 0/1 work/g/x.log`, then look at it with `robot/look.sh` (OPENNV_GUN_SIDES=1 gives both sides). Windowed runs need the turn tool.
`guns/c_energy_pistols.py`: `Pistol.shade` removes buried faces of the whole gun at once. Moving pieces need shading apart, or holes show when they move.

## Left to do, by kind
- Pistols with cells or needles: needler_pistol, gauss_pistol.
- Magazine: smg_10mm, assault_rifle(+ext), tommy_gun, p90c, grease_gun, bozar, fn_fal(+night), g11, g11e, xl70e3, light_support_weapon, m60, sniper_rifle, hk_caws, jackhammer, combat_shotgun.
- Bolt or single: hunting_rifle(+scoped), pipe_rifle, red_ryder(+le), jonnys_bb_gun.
- Shells: shotgun, sawed_off.
- Cells: laser_pistol, plasma_pistol(+ext), plasma_rifle, laser_rifle(+ext), turbo_plasma_rifle, alien_blaster, solar_scorcher, m72_gauss_rifle, phazer, pulse_pistol, pulse_rifle, magneto_laser_pistol, gatling_laser; powered melee takes cells too.
- Packs and heavy: minigun, avenger_minigun, vindicator_minigun, flamer, improved_flamer, rocket_launcher.
- Fallout 3 and New Vegas guns: their models already have named moving parts. TTWVR's installed handling table shows how each behaves; use it as a reference for behaviour only and never copy it.

## Known faults
- Desert Eagle, both: a sliver of the slide shows through the back of the left hand while pulling it.
- While loading, the scripted hands ask the left wrist for up to about 25 degrees more than a person has; the arm stops at its limit and the palm stays in place.
- A single forearm bone takes all the twist, now at most 85 degrees; spreading it along the arm would look better still.
- Not tested: changing ammunition, picking up a dropped magazine, the triple tap that turns the guide off.
- About 10 creature and turret weapons still use other models.
- `land.py` and `film/mine.txt` do not know the pistols' new files.

## What the owner asked for
- Hands and arms must look human everywhere, permanently. No thumb through fingers, no hand or controller through the other, no wrung arms.
- New guns show how to load them with the guide in the world, in the style of the owner's Filthy Casuals add-on.
- It is "the TTWVR code", not the owner's.
- Take turns with the turn tool, and close New Vegas between runs.

## Others
- T4WVR ("Mod readiness review") converts our weapons to NIF. Tell it before renaming uniforms in weapon-surface.gdshader or the vertex colour channels (R open, G edge, B piece). Grip at the origin, +X barrel, +Y up, metres. Textures baked from the owned games are never committed.

## Added after the last check
- When a hand cannot turn as far as the controller, the gun follows the hand. `refusedTurnDegrees` and `refusedMoveMeters` in the arm's State say by how much. Whether shots should then follow the gun or the controller in New Vegas is not settled.
- `NativeXrContactAudit` needs a New Vegas save. `local/combat-fresh-campaign.json` lists preorder weapons this install lacks; drop those (0x1735d0 to 0x1735ef) from a copy, and add 0x07ea24, the varmint rifle, so that the two-handed checks run.
- art/classic/weapons/weapons.blend holds the nine pistols as one piece still; their moving parts come from the scripts in guns/ here.
