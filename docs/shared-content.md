# Shared content

OpenNV owns the content of Fallout, Fallout 2 and Fallout Tactics: who is who, what things look like, how they move and
what happens. T4WVR turns the same content into worlds for New Vegas in VR. This page is the contract between them. What
is done and what comes next stands in `docs/plan.md`. Version 1 is a draft until T4WVR has held it against what its
compiler reads.

```
owned games + authored content -> OpenNV runtime -> Godot
                               -> shared export  -> any other engine
```

The export is written by the same readers and the same rules the running game uses. It never has a second opinion: where
the game asks a class of ours, the export asks the same class. Whoever reads an export needs neither Godot nor our code.

## Two kinds of content

| Origin | What | Where it may be |
| --- | --- | --- |
| `authored` | Made by us: models, casting, site recipes, camera work, handling of weapons, voices of our own | In Git and in packages |
| `local` | Made on the player's computer from the player's own games: maps, land, texts, scripts, recordings, clothes and faces that start from owned files | On that computer only |

Every file of an export says which it is. A package may hold `authored` files only, and the check refuses anything else.
A face fitted to an original portrait is `local`, also when only its numbers are kept.

## Layout

```
<folder>/<game>/export.json         what is here: modules, files, hashes, what each was made from
<folder>/<game>/<module>/...        the content
<folder>/<game>/models/...          authored models, each once, in the folders they have under runtime/assets/classic
```

`<game>` is `fallout-1`, `fallout-2` or `fallout-tactics`. Modules can be read one by one:

| Module | Holds |
| --- | --- |
| `world` | Land, roads, water, settlements, sites, one file per map and floor: shapes, surfaces, collision, walkable ground, doors, ways out |
| `people` | Everybody described by hand, everybody else by the rule that dresses them, where each stands, and the poses and falls we made |
| `items` | Weapons, ammunition, armour and things: model, moving parts, grips, how a gun is loaded, sounds |
| `creatures` | Bodies, bones, clips and what they are for, habits of the wild |
| `talk` | Conversations as a graph, scripts as readable steps, quests, factions, encounters, shops, what a save remembers |
| `films` | Every staged film: places, camera, actors, light and sound on one clock |
| `missions` | Tactics: every mission with its scenery, people, things, zones, speeches and triggers, the kinds everybody and everything is made from, rules, texts, world map, sounds and films |

## Rules for every file

- JSON in UTF-8, keys as in the schema, plus raw little-endian arrays (`.bin`) where a list would be long. A JSON row
  names the array by file, offset, count and element type.
- Metres, seconds, radians. X right, Y up, -Z forward, right-handed. Turns are quaternions `[x, y, z, w]`.
- Map tiles keep the original's number. `world/grid.json` holds the one formula from tile to metres and a table to test it with.
- Every document names its schema as `opennv-shared/<module>/v<major>.<minor>`, or `opennv-shared/<module>.<kind>/...` where a
  module has several kinds of documents. A new minor version only adds. Anything that a reader of the old version would
  misunderstand is a new major version.
- `Id` gives a thing its identity. The same words under any other key speak of that thing.
- A list in a `.bin` file is named by `File`, `Offset` (bytes), `Count` (elements) and `Type`: `float32`, `int32`, `uint32`,
  `int16`, `uint16` or `uint8`, with `x3` behind it where three numbers make one element.
- A model of ours is named by its path in the export (`models/props/hunting_rifle.glb`), one of the owned New Vegas by its
  path there (`meshes/...`).
- A prop, a desk or whatever else surrounds a person is a list of pieces. Each has a place, a turn, a size and either a
  model or a person frozen in a pose from `people/moves.json`. A single model is a list of one.
- Documents may be nested deeply: a reader has to follow 512 levels, because questions in scripts stand in each other.
- A thing that OpenNV itself cannot do yet, or that the format cannot say, is listed in `<module>/unsupported/<part>.json`
  with its identity and the reason. Nothing is left out in silence.

## Identities

An identity never changes once it has been published, whatever happens to names, order or models.

| Of | Form | Example |
| --- | --- | --- |
| A person | `<game>/person/<key>` | `fallout-1/person/killian` |
| One placed individual | `<game>/placed/<map>/<floor>/<serial>` | `fallout-1/placed/junkent/0/212` |
| A kind of thing | `<game>/item/<pid>` | `fallout-1/item/9` |
| A creature's body | `<game>/creature/<art>` | `fallout-1/creature/maddog` |
| A kind of person or animal, with its stats | `<game>/critter/<number>` | `fallout-1/critter/164` |
| A map | `<game>/map/<file>` | `fallout-1/map/junkent` |
| A mission of Tactics | `<game>/mission/<file>` | `fallout-tactics/mission/mission01` |
| Somebody or something in a mission | `<game>/mission/<file>/<slot>` | `fallout-tactics/mission/mission01/441` |
| A kind of person or thing in Tactics | `<game>/entity/<path>` | `fallout-tactics/entity/weapons/pistols/berettapistol` |
| A conversation, a film | `<game>/talk/<script>`, `<game>/film/<name>` | `fallout-1/film/walkm` |

The key of a person is their script, and where several people share one, a word of our own behind it:
`fallout-2/person/ncdrgdlr.corner`. The serial of a placed individual is the one the map file itself gives, so two people
with one script on one map stay two people. The slot is the number the mission's own file gives. In a file name or path that becomes
part of an identity, letters are small and blanks are `_`. A retired identity stays in `shared/retired.json` and is never given again.

## The command

```
dotnet run --project tools/OpenNV.SharedContent -c Release -- export fallout-1 --install <folder> --stage <New Vegas data> --to <folder>
... export fallout-1 --only people,items ...      some modules
... export fallout-1 --only world/junkent ...     one part of a module
... export fallout-tactics --install <folder> --to <folder>    Tactics, which needs no New Vegas data and has only `missions`
... check <folder>                                 schemas, hashes, identities, references, missing files, origin
... compare <older folder> <newer folder>          what came, went and changed, and whether a reader has to change
```

A second run only writes what changed. Each part remembers the hashes of everything it was made from: owned files,
configuration, models and the exporter's own version. `world` and `films` start Godot without a window for the time of the
export, because the rooms and scenes they describe are built there. A model that is missing is reported with the person or
thing that needs it, and an export that fails leaves the older one as it was.

The conditions and actions of a Tactics trigger are steps with named values; `missions/steps.json` says what each means. A value
that is missing in a document of `missions` is the game's usual one, which stands in none of its files.

Faces fitted to the original portraits come from a file on the player's computer, outside Git:

```
... local-faces <older cast of T4WVR> <new local file>    turns their numbers into such a file
... export <game> ... --local-faces <local file>          uses them instead of our own words; the looks stay `local`
```

## Who does what

| OpenNV | T4WVR |
| --- | --- |
| Content, identities, schemas, exporter, fixtures, `check` and `compare` | Reads one pinned export, turns it into ESP, ESM, BSA and NIF |
| Says what is unsupported | Says which rows it does not build yet, by identity |
| Never writes into the other project | Never edits content; sends wishes and corrections back as changes to OpenNV |

`shared/schemas` holds the schemas and `shared/fixtures` a small export of authored content only. Both projects run the
same check against both. Both are written by the exporter itself (`... schemas` and `... fixture`), and
`contract-tests/SharedContentProbe` fails when they no longer say what it writes. With an export, the game's folder and the
New Vegas data as arguments the same probe asks the running game's own classes and compares. T4WVR pins `export.json` by its hash. When a new export arrives, `compare` tells what to rebuild.
