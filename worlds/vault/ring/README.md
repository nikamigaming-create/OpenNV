# The fighting ring

*Conflict Resolution*, by Filthy Casuals, for plain New Vegas: one against one in a narrow vault room, seen from the side. All names, looks, words and rules are our own. The wish behind it is in `docs/plan.md`.

## What is proven in the running game

- Two people stand on one line and are seen from the side. They only go left and right, jump and duck, and always face each other.
- When a fight is stopped or a menu opens, the place, the look, first or third person, the controls and the game's idle camera are as before.
  When one leaves the room, all of that is given back except the place, because one is somewhere else then. The same after loading a save that was made in the middle of a fight.
- The computer plays both sides or one. Blows land and are counted, and can be ducked, jumped over and guarded. Seven blows that everybody knows, and one special move for each of the four.
- All six endings run from the call to the end: four brutal ones, *Second Childhood* and *the Apology*.
- Big blows throw their word into the room, where it stands, breaks and falls. RobCo's board counts, its loudspeaker speaks.
- The announcer introduces the two, each seen close, and calls the fight; the fighters and the loudspeaker speak their lines; every blow has a sound of our own.
- The bell: ringing it brings up the terminal, and its questions lead into a fight. Being right pays 50 caps and wins over the one who lost.

## What is not tested yet

- Real keys, mouse and gamepad. In the tests scripts press the keys. Two people at one PC therefore neither.
- Whether the computer is a good opponent for a person: so far it has only fought itself and scripts.
- The last build of the sounds: 32 lines, mostly Wick's and Mister Pleasant's, the balance of voices and blows and the longer endings came after the last run in the game.
- Whether the sound is right to the ear beside the game's own music and at other volumes.
- Other screens than sixteen to nine, and other mods that change the first person's view.
- The room has no door from or to the vault yet, and the cheat menu does not know it yet. In a headset the plugin does nothing yet.

## How one gets a fight

The committee is out, but its bell still works. Whoever rings it picks who speaks for them and who is wrong, and bets 25 caps; being right pays 50.
Two people at one PC can settle it among themselves, for no caps: one at the keyboard, the other with the gamepad, or each with a gamepad.
Agnes Marrow speaks for anybody, the others only once they have been beaten. With all four, the vacant seat is the player's, with 200 caps.
Who speaks for the player is kept in the save as `_FCRingSpeakers`, one bit for each; the cheat menu can set it to 15.

## What only one of them can do

| Who | What | Keys | What helps |
| --- | --- | --- | --- |
| Agnes Marrow | *Point of Order*: the committee's Stealth Boy. Gone, and behind the other one | down, back, punch | guard, duck |
| Deacon Ham | *Cold Cut*: the gas bottle from the cold store. Whoever is hit stands in ice for a moment, but not twice in a row | down, forward, punch | guard, duck, jump |
| Wick | *Full Steam*: across the whole room on a jet of steam | back, forward, heavy | guard, jump |
| Mister Pleasant | *Small Print*: a small revolver from the false bottom of the sample case | down, forward, punch | guard, duck, jump |

## How it works

| File | What it does |
| --- | --- |
| `fight.hpp` | the rules, without the game; `try.cpp` plays hundreds of fights of them |
| `fighters.hpp`, `cast.py` | the four fighters: how they fight and talk; their heads and clothes |
| `view.hpp` | the picture from the side, and giving everything back |
| `people.hpp`, `hands.hpp` | the bodies, and the keys |
| `board.hpp`, `terminal.hpp`, `machines.hpp`, `machines.py` | RobCo's arbitration board, loudspeaker and terminal: real machines before the player's eyes, with every valve and letter a thing of its own. The letters are traced from the terminal font of the player's own game |
| `models.hpp`, `props.hpp`, `endings.hpp` | our models, those with moving parts, and the endings |
| `words.hpp`, `letters.py`, `strokes.py` | the comic words and the committee's signs, as letters off a sign on the Strip. A blow whose word has no letters stops the build |
| `voices.hpp` | who may speak: one voice at a time, and whoever has less to say waits or keeps quiet. The silences belong to it |
| `caller.hpp` | what the announcer, the loudspeaker and the two themselves say to what happens |
| `introduction.hpp`, `stage.hpp` | before the first round the announcer names the two, each seen close. Any button ends it. Whom he has introduced once only gets the name from then on |
| `sound/`, `sounds_made.hpp` | every blow, cry and line, see below |
| `seat.hpp` | the bell: who fights, for how much, and what one wins |
| `plugin.cpp` | ties it together; its first lines list what a test can ask for |
| `movements.py` | copies the game's fists on the player's PC, so that they play on demand, and makes our own movements from its poses |
| `effects.hpp`, `puffs.hpp`, `puffs.py`, `tricks.py` | what one sees of blows and special moves: flashes, sweat, dust, steam, cold, ice, a shot |
| `shapes/` | our models, made in Blender: `look.sh <name>` builds one and draws it; `robco.sh 48` builds and photographs RobCo's machines |
| `ring.py` | builds `mod/`: the room, the people, the movements' records and the models |
| `game/` | tests in the running game: `try.sh <minutes> <first or second>` from a terminal |

Build the sounds with `python sound/made.py`, the plugin with `build.cmd` and the mod with `python ring.py`, in this order. Heads and clothes are made from the player's own game files, so `mod/` is never shared.

## The voices and the blows

`sound/lines.py` says who speaks what. `speak.py` speaks it with voices of our own, each made once from a description and kept in `first/`: the
owner has approved this announcer, so further lines of his are spoken from `first/caller.wav`. `weigh.py` measures the takes against a ring
announcer of 1953, `voices.py` picks one, holds the names and lets it sound like a hall, a loudspeaker or somebody close by. `sounds.py` makes the
blows out of noise and numbers. `made.py` writes all of it into `mod/` and says in `sounds_made.hpp` how long every line lasts. It also refuses to
build when the loudspeaker shows something else than what is said. Nothing in here is taken from a game or from a real person.

## The film

`film/` cut the test films into one and gave it its sound: `music.py` plays the tune, `story.py` is the order of the scenes, and `mix.py <film>` puts
it together from `game/films` and `run.log`, the plugin's notes of that run. The test films are gone; for another film the run is filmed again
(`game/second.py`) and `story.py` gets its new times.
