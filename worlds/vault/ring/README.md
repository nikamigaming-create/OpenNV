# The fighting ring

*Conflict Resolution*, by Filthy Casuals, for plain New Vegas: one against one in a narrow vault room, seen from the side. All names, looks, words and rules are our own. The wish behind it is in `docs/plan.md`.

## What is proven in the running game

- Two people stand on one line and are seen from the side. They only go left and right and duck, and always face each other.
- When a fight is stopped, or a menu opens, the place, the look, first or third person, the controls and the game's idle camera are as before.
  When one leaves the room, all of that is given back except the place, because one is somewhere else then.
- Two rivals fight by themselves; blows land and are counted; big blows throw their word into the room, where it breaks into its pieces.

## What is not tested yet

- How a jump looks, and loading a save that was made in the middle of a fight.
- The fist movements as they look now. In the first run they did not play, so they were changed.
- The board's writing, the new room, the fighters Wick and Mister Pleasant, *Second Childhood* and *the Apology* are built, but have not been in the game.
- Real keys, mouse and gamepad. In the test, scripts press the keys.
- The brutal endings are not made yet. In a headset the plugin does nothing yet.

## How it works

| File | What it does |
| --- | --- |
| `fight.hpp` | the rules, without the game; `try.cpp` plays hundreds of fights of them |
| `fighters.hpp`, `cast.py` | the four fighters: how they fight and talk; their heads and clothes |
| `view.hpp` | the picture from the side, and giving everything back |
| `people.hpp`, `hands.hpp`, `board.hpp`, `hud.xml` | the bodies, the keys, and what stands over the fight |
| `props.hpp`, `endings.hpp`, `words.hpp` | our models with moving parts, the endings, the comic words |
| `plugin.cpp` | ties it together; its first lines list what a test can ask for |
| `shapes/` | our models, made in Blender: `look.sh <name>` builds one and draws it |
| `ring.py` | builds `mod/`: the room, the people, the movements' records and the models |
| `game/` | tests in the running game: `try.sh <minutes> <first or second>` from a terminal |

Build the plugin with `build.cmd` and the mod with `python ring.py`. Heads and clothes are made from the player's own game files, so `mod/` is never shared.
