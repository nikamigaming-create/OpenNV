# The fighting ring

*Conflict Resolution*, by Filthy Casuals, for plain New Vegas: one against one in a narrow vault room, seen from the side. All names, looks, words and rules are our own. The wish behind it is in `docs/plan.md`.

## What is proven in the running game

- Two people stand on one line and are seen from the side. They only go left and right and duck, and always face each other.
- When a fight is stopped, or a menu opens, the place, the look, first or third person, the controls and the game's idle camera are as before.
  When one leaves the room, all of that is given back except the place, because one is somewhere else then.
- Two rivals fight by themselves; blows land and are counted; big blows throw their word into the room, where it breaks into its pieces.

## What is not tested yet

- The fists. The game does not play its own fist files on demand and the second run ended at the second punch, probably because of them; now `movements.py` makes copies that it should play.
- How a jump looks, and loading a save that was made in the middle of a fight.
- The endings: *Second Childhood*, *the Apology* and one brutal ending for each fighter. They are built, and their models were only seen in Blender.
- The bell, its questions, the bets and the seat that one can win. The fighters Wick and Mister Pleasant.
- Real keys, mouse and gamepad. In the test, scripts press the keys; the gamepad needs a person.
- The room has no door from or to the vault yet, and the cheat menu does not know it yet. In a headset the plugin does nothing yet.

## How one gets a fight

The committee is out, but its bell still works. Whoever rings it picks who speaks for them and who is wrong, and bets 25 caps; being right pays 50.
Agnes Marrow speaks for anybody, the others only once they have been beaten. With all four, the vacant seat is the player's, with 200 caps.
Who speaks for the player is kept in the save as `_FCRingSpeakers`, one bit for each; the cheat menu can set it to 15.

## How it works

| File | What it does |
| --- | --- |
| `fight.hpp` | the rules, without the game; `try.cpp` plays hundreds of fights of them |
| `fighters.hpp`, `cast.py` | the four fighters: how they fight and talk; their heads and clothes |
| `view.hpp` | the picture from the side, and giving everything back |
| `people.hpp`, `hands.hpp`, `board.hpp`, `hud.xml` | the bodies, the keys, and what stands over the fight |
| `props.hpp`, `endings.hpp`, `words.hpp` | our models with moving parts, the endings, the comic words |
| `seat.hpp` | the bell: who fights, for how much, and what one wins |
| `plugin.cpp` | ties it together; its first lines list what a test can ask for |
| `movements.py` | copies the game's fists on the player's PC, so that they play on demand |
| `shapes/` | our models, made in Blender: `look.sh <name>` builds one and draws it |
| `ring.py` | builds `mod/`: the room, the people, the movements' records and the models |
| `game/` | tests in the running game: `try.sh <minutes> <first or second>` from a terminal |

Build the plugin with `build.cmd` and the mod with `python ring.py`. Heads and clothes are made from the player's own game files, so `mod/` is never shared.
