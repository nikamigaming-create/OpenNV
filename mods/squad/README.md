# Squad orders

`python -B mods/squad/squad.py <new-folder>` writes an independent `Squad.esp`
and its NVSE scripts. Choose an absent directory. The writer refuses to replace
an existing one. It shares the Python record writer in `mods/high-water/kit` and
requires NumPy. Only `FalloutNV.esm` is a master. The scripts use xNVSE and JIP
LN. The mod has no map, preselected actors or recruitment quest.

## In play

Once the campaign has enlisted someone, press **G** or **Back + left shoulder**.
Pick Everyone or one living soldier. To send people somewhere, mark a
rendezvous while standing there. Later choose Go to rendezvous. Guard my
position keeps a larger area around the place where you gave the order.
For Attack that, put the actor under the crosshair before opening the radio.
The radio captures the target when it opens. Fire and stance has a separate
hold, release, crouch and stand. A new movement order cancels a specific
attack. A crouch leaves the destination alone.

Only campaign actors marked safe to switch can trade places. Select that
soldier and Take over. Return to my body appears on the first page. Stay
close enough for both bodies to remain loaded. Let one exchange finish
before opening the radio again. The engine player reference remains
`player`. The exchange swaps places, appearance, health fractions, equipped
non-quest items and the relevant ammunition. It leaves the Pip-Boy in place.
It does not swap the full character sheet, player name or inventory.

## Calling from a campaign

Use `CompileScript "Squad/Join.txt"`, then `Call` with the arguments below.
Names in the table refer to files under `nvse/user_defined_functions/Squad`.
A zero result means refusal unless specified.

| Call | Result |
| --- | --- |
| `Join actor` | Stable slot from 1 to 5. Joining again returns the same slot. The player makes six. |
| `Slot actor` | Slot, or zero when absent. |
| `Members` | Array of enlisted references in slot order, including casualties. Use `GetDead` and `GetPos` on each actor. |
| `Leave actor` | One after restoring controls and dismissing the actor. Other slots stay put. |
| `AllWithin point radius` | One if the player and every living member are in range, in the same world or interior. A disabled living member blocks arrival. |
| `Order recipient code target` | Number accepting. Use `player` for everyone. Pass `player` for an unused target. |
| `Pause`, `Resume` | Remaining pause depth. The first pause releases actors. The final resume reapplies orders. |
| `Spare actor 1`, `Spare actor 0` | One on success. Protects against **all** hits with the ghost flag. Pair these calls to restore the previous flag. |
| `TakeOver actor`, `Return` | One when a transfer starts. While `player.AuxVarGetFlt "_FCSqStage"` is positive a transfer is in progress. |
| `Player` | Current campaign identity. This returns the enlisted actor during a takeover and the player after return. |
| `Open` | One when the radio opens. Other input adapters can call this same entry point. |

Movement codes are 1 follow, 2 wait, 3 travel to the target then wait, and
4 guard the target's current position. Code 5 orders an attack on a living,
non-protected target outside the squad. Code 6 holds fire, 7 releases fire,
8 crouches and 9 stands.

For a single-instance actor whose base belongs to the campaign,
`actor.AuxVarSetFlt "_FCSqAllowSwitch" 1` opts into switching. Do not opt in
a shared actor base. Face changes apply to the base. Return before
dismissing that actor or unloading the scene. Do not rely on recovery from
death or a reload in the middle of a switch.

## Checks

Run `python -B -m unittest discover -s mods/squad` to check synthetic records,
loadouts and script references. This needs the High Water build dependencies.

The inspector reads the existing Miami and Everglades geometry in place.
For play it prepares a single temporary mod with both fresh plugins,
production scripts and links to local art. It checks model identities,
filenames and bounds against the current build before linking anything.
The overlay uses the staged test master and runs under the build gate.
Leaving the inspection removes the overlay and retains the original build.

For repeated Miami, stairs or inspector checks, set the process variable
`HW_SQUAD_RECEIPT=1`. The first run remeasures every model and checks the
vegetation grid against the local art before writing one 65-byte digest
in `local/high-water/.squad-model-receipt` beside that worktree's mod.
Later checks verify the builder sources, runtime versions, local plugin
and linked art before reusing those dimensions and tile indices. Each run
still builds both plugins, navigation, NPCs, skins and scripts anew.
Changed files or an invalid receipt stop the check. Leave the variable
unset for a full remeasurement without reading or replacing the receipt.

The local private test host accepts `squad_wire` with the High Water trials
directory. Run it through the game lane. Set the process variable
`HW_SQUAD_ALONE` to the absolute path of `local/bench/alone.sh` so only
the mod build holds the build gate. Its default stop trial checks radio
pages, individual and group movement, pause, roster, health and equipment.
The process variable
`HW_SQUAD_TRIAL=miami` selects the story trial. It measures current model
bounds and uses local artwork in the High Water worktree, builds new plugin
records and substitutes only the trial steering input. After landing the
story trial sets the heading, holds the assigned forward key inside the game,
then releases it between waypoints. It activates the dropped weapon by
script. It records no pictures or sound.

`HW_SQUAD_TRIAL=roster` requires an empty disposable test profile. It
checks the five-soldier limit and one private save and reload. It changes
the orders and membership after saving and checks all five soldiers again
after moving away from the restored position.

`HW_SQUAD_TRIAL=controls` checks the same five-person roster, then
tests G and the mapped forward control in the private game. It measures
the menu, control state and displacement on open ground. This is a
separate test because background input can fail even when orders and
the save work. It sends no desktop events and makes no save.

`HW_SQUAD_TRIAL=stairs` uses the real house and navmesh with only the
opening story callback omitted. The test spawns one soldier on the ledge
and issues twenty travel orders between the ledge and roof, alternating
standing and crouched journeys. It requires an intermediate position on
the staircase, the ordered stance, held fire and arrival at the correct
height. Allow seven minutes. This does not test the boat or opening.

`HW_SQUAD_TRIAL=deck` selects a four-round movement batch plus an attack.
Set `HW_SQUAD_BATCH` to the first batch, zero through nineteen. With
`HW_SQUAD_BATCHES` set to two or three, the same game covers that many
consecutive batches. Allow seven, twelve or seventeen minutes in the game
lane for one, two or three batches. All twenty are needed for a full sweep.
Set `HW_SQUAD_AIM=1` to run the attack through the radio. This variation
places the trial bird closer, turns the camera until the game identifies
the target, and checks which reference the menu captured. It never sets
the target directly. Without this option the attack calls the campaign API.
Batch zero also tests twenty cycles of crouching and holding
fire followed by standing and releasing fire. It reads back the resulting
state on all three actors each time. A partial batch fails.

The private host owns the game,
isolated profile and cleanup. These are diagnostics. Physical controls,
ordinary play, reloads, other campaigns and VR require separate live checks.
