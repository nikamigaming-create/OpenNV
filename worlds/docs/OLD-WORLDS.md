# OpenNV by Filthy Casuals: the Old Worlds Builder

The Old Worlds Builder turns your own copies of Fallout and Fallout 2 into two
worlds you can walk through in New Vegas. It works like the Tale of Two
Wastelands installer: it reads your games, builds on your PC and writes ordinary
Mod Organizer 2 mods. The same two mods also run in Tale of Two Wastelands, flat
and in VR.

**Never share or upload what it builds.** The two mods hold words, maps and
voices from your games. Only the builder itself may be passed on.

This is a test version. What is still missing is listed at the end.

## What you need

| | |
| --- | --- |
| Fallout and Fallout 2 | Both installed |
| Fallout: New Vegas | With Honest Hearts, Old World Blues and Lonesome Road |
| To play | Mod Organizer 2, xNVSE and JIP LN NVSE Plugin |

Fallout 3 and Tale of Two Wastelands are not needed. Whoever plays Tale of Two
Wastelands uses the same mods.
Dead Money, Gun Runners' Arsenal and the four small packs are not used.
Fallout 3 alone cannot run these worlds: they need New Vegas's engine.

For building you also need:

- 64-bit Python 3.11 or newer.
- A folder of OpenNV with its exporter, built once, and the Godot version it
  names. OpenNV's own `README.md` says how to get both.
- ffmpeg, for the voices in Junktown. Without it those people are silent.
- 9 GB of free space while it works. The two finished mods take about 3 GB.

## Build

1. Unpack the builder into a folder of its own, outside every game.
2. Start `Build Old Worlds.cmd`. The first start installs three Python packages
   into the builder's own folder and needs the internet for that.
3. Check the folders. Those that Steam, GOG or Epic know of are filled in.
   Leave The Long Haul empty unless you have that mod and want the extra below.
4. Choose where the finished mods go. The `mods` folder of Mod Organizer is a
   good place. The builder refuses to write into a game folder.
5. Press **Build both worlds**.

It first lists every program and folder and says what to do about each one that
is missing. Nothing is built before that list is clean. Reading the old maps
takes about ten minutes the first time and is kept, so a build that was stopped
goes on where it was. A small black window opens meanwhile. Leave it open.

The same without the window:

```powershell
& ".\Build Old Worlds.cmd" --output "D:\Mod Organizer 2\mods"
```

`--look` only prints the list. `--world fallout-1` builds one world. `--help`
names the rest.

## Play

Press F5 in Mod Organizer. Two mods appear at the bottom of the left list:
`OpenNV by Filthy Casuals - Southern California`, made from Fallout, and
`OpenNV by Filthy Casuals - New California`, made from Fallout 2. Switch them on, and tick `FCFallout1.esp` and
`FCFallout2.esp` on the right. They are master files, so Mod Organizer lists them right after
the `.esm` files; that is correct. Then start the game through xNVSE.

| World | Way in |
| --- | --- |
| Southern California | A road radio beside the old freight yard at Jean |
| New California | A road radio in the west pass above Goodsprings |

Each gate has its own map marker. Use the radio to walk on. In between lies one
stretch of road, which changes a little on every trip.

With the Mod Configuration Menu installed, each world has a page of its own there
with two switches: news of the road, and raiders on the road. The worlds work the
same without that menu; both switches are then on.

## The extra for The Long Haul

The Long Haul is the road between the Mojave and the Capital Wasteland, and needs Tale
of Two Wastelands. If you have it, choose the folder that holds `FCTheLongHaul.esp`
(or add `--long-haul "that folder"`). Each world then gets a second small mod, for
example `OpenNV by Filthy Casuals - Southern California to The Long Haul`, with a gate at Black Cable's fence in Sandy
Valley, on foot or by car. Switch it on together with the world, and tick its
plugin below `FCTheLongHaul.esp` and the world's own plugin. The worlds themselves
stay the same and work without it.

## The voices

Whoever was recorded for the old games speaks with that recording. Everybody
else was only ever text. The builder records them with a voice studio on your own
computer (Qwen3-TTS), each with a voice that fits them, in the order of the story.
That takes a night for each game. It can be stopped at any time and goes on where
it was. Without the studio those lines stay on screen for as long as they take to
read.

## When something is wrong

| What you see | What to do |
| --- | --- |
| "is a game folder" | Choose a folder outside Steam and outside every game |
| "exists and this builder did not make it" | Rename or move your own folder of that name |
| "does not hold FCTheLongHaul.esp" | Choose the folder of The Long Haul itself, or leave that line empty |
| "OpenNV's exporter stopped" | The lines below it say why. Start again: finished maps are kept |
| The game stops while it starts | A master is not ticked. Tick the three add-ons. For the extras, also tick The Long Haul |
| "needs xNVSE" or "needs JIP LN NVSE" in the game | That program is missing or old. Install it, and start the game through xNVSE |

The builder keeps what it read in `local/worlds/exports`. Delete that folder when you
do not want to build again.

## Not there yet

- Only Junktown in Fallout 1 has conversations, a quest, a shop and a law. Every
  other town in both worlds has its people and its buildings, but nobody to talk to.
- Underground maps, doors into houses, and some districts of Fallout 2 are missing.
- A Ferris wheel and a diner sign are left out, because New Vegas has none.
- The gates are for walking. Driving through needs The Long Haul and its extra.
- In Tale of Two Wastelands the Mojave's water looks as it does in New Vegas alone.
