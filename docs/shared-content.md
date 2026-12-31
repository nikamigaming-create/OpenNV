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
| `authored` | Made by us: models, heads and faces, casting, site recipes, camera work, handling of weapons, voices of our own | In Git, in releases and in packages |
| `local` | Made on the player's computer from the player's own games: maps, land, texts, scripts, recordings, clothes and faces that start from owned files | On that computer only |

Every file of an export says which it is. A package may hold `authored` files only, and the check refuses anything else.
A head we modelled ourselves is `authored`, also when an original portrait was looked at for it. A face that a program fitted
to an original portrait is `local`, also when only its numbers are kept.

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
| `districts` | Tactics: everything that stands in one mission, as surfaces and models |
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
... export fallout-tactics --install <folder> --to <folder>    `missions` of Tactics, which needs no New Vegas data
... export fallout-tactics --only world,districts/mission09 --stage <New Vegas data> --godot <program> ...    its land and what stands in it
... check <folder>                                 schemas, hashes, identities, references, missing files, origin
... compare <older folder> <newer folder>          what came, went and changed, and whether a reader has to change
```

A second run only writes what changed. Each part remembers the hashes of everything it was made from: owned files,
configuration, models and the exporter's own version. `world`, `districts` and `films` start Godot in a small window for the time of the
export, because the rooms and scenes they describe are built there. A model that is missing is reported with the person or
thing that needs it, and an export that fails leaves the older one as it was.

The conditions and actions of a Tactics trigger are steps with named values; `missions/steps.json` says what each means. A value
that is missing in a document of `missions` is the game's usual one, which stands in none of its files.

Faces fitted to the original portraits come from a file on the player's computer, outside Git:

```
... local-faces <older cast of T4WVR> <new local file>    turns their numbers into such a file
... export <game> ... --local-faces <local file>          uses them instead of our own words; the looks stay `local`
```

## The land of Tactics

Every place of the campaign lies in one land, 14.6 by 7.7 km at 3 m for each dot of the game's own map. That is too large for one
document and for one New Vegas world, so it is built in pieces. All lengths, axes and cells are those of the other lands.

| Document | Holds |
| --- | --- |
| `world/province.json` | Every place with its middle, size, height and ways in, every road, the roads that leave the land, and which pieces are built |
| `world/lands/<piece>.json` | One piece in the shape of `world/land.json`: ground, roads, plants, light, towns and passages. `Corner` is the cell of the province it begins with. |
| `world/stuffs.json` | What the names of materials in `districts` and in the strips round towns mean |
| `districts/<mission>.json` | What stands in one mission |

What is different from `world/land.json` of Fallout and Fallout 2:

- Towns have sizes of their own. There is no `Plot`; each town `Stands` with its `Origin`, the ground from `From` to `To`, and a
  document of `districts`. A point of the mission lies at `Origin` plus that point.
- The land rises or sinks to the rim of each town within `Seam` metres. `Heights` already has that. The `Strip` of a town is the
  ground to be seen there; where `Covered` is one, the land itself has to stay out of sight if both are drawn.
- `Sites` are pieces kept level and free for something of our own, such as The Long Haul on the west road out of St. Louis.
- `Passages` say where one goes: over the edge of a `town`, through a `door` to what lies under the hills, or `out` along a road that
  crosses the edge. An `out` names the next place on its road, or the `Way` out of the whole land.

`check` also follows a land: every cell has a height, roads and passages lie in it and on the ground, a road that crosses the edge has
its passage, and every place of the province is there once and can be reached by road.

## From the first export to this one

T4WVR's compiler was written against an earlier export of the land and the maps, `opennv-classic-land-export/v1` and
`opennv-classic-map-export/v1`. This is every field its code reads and where the same thing is now.

What is different in general:

- Lists are no longer files of their own or pairs of start and length. Each is named by `File`, `Offset`, `Count` and `Type`.
  `order` was always 32 bit; now `Type` says `uint16` or `int32`. Normals are `int16x3`, colours of corners `uint8x4`.
- A map is one document with all its floors, not one file for each. Numbers of shapes, surfaces and pictures count for all
  floors of the map.
- Pictures that the player's own New Vegas data holds are no longer copied. `Owned` is their path there.

**The land**, `land.json` and its four files, is `world/land.json`:

| Then | Now |
| --- | --- |
| `width`, `height`, `metres` | `Width`, `Height`, `Metres` |
| `sea` | `Sea` |
| `middle`, `half` | `Plot.Middle`, `Plot.Half`; `Plot.Rule` is the formula from a map to the land |
| `heights.f32`, `road.f32`, `water.u8` | `Cells.Heights`, `Cells.Road`, `Cells.Water` |
| `colours.rgba8` | `Cells.Colours`, three bytes. Then it was the original's painted map; now it is what our ground looks like from above. |
| `places[]`: `name`, `at`, `level`, `under` | `Towns[]`: `Name`, `At`, `Level`, `Under` |
| `places[].ways[]`: `name`, `map` | `Towns[].Entries[]`: `Name`, `Spot.Map` (an identity, not a path) with `Spot.Floor`, `Spot.Tile` and `Spot.Rotation` |
| `roads[]` | `Roads[].Way` |
| `sites[]`: `at`, `level`, `clear` | `Sites[]`: `At`, `Level`, `Clear` |
| `maps/sites.json` | `Seen` in the same document. Places are those of the land and no longer about the middle of each site; `Name` is the site's name. |

**A map**, `maps/<name>-<floor>.json`, is `world/maps/<name>.json`. `Floors[]` is in the order of the floors, `Floor` is the number:

| Then | Now |
| --- | --- |
| `walkable` | `Floors[].Ground.Walkable` |
| `floors`, `roofs` | `Ground.Squares`, `Ground.Roofs`: rows of `Ground.Pictures`, with 65535 where there was -1 |
| `grounds[id].wild` | `Ground.Pictures[].Wild` |
| `objects[]` that are no people: `serial` | `Floors[].Things[]`: the last part of `Id` |
| `objects[].type`, `subtype`, `door` | `Things[].Kind`. A door that can move is in `Doors` too. |
| `objects[].pid` | `Things[].Prototype`, and `Item` for what can be carried |
| `objects[].art` | `Things[].Picture`, without folder and ending |
| `objects[].tile`, `at`, `rotation` | `Things[].Tile`, `At`, `Rotation`. `At` now has the original's shift within the tile and the height of the ground. |
| `objects[].flags` & 1, & 0x10 | `Things[].Hidden`; `Things[].Solid` is true for scenery and walls that have neither |
| `objects[].script` | `Things[].Script`, the name of the program and no longer the number in the map |
| `objects[].inventory`, `quantity` | `Things[].Holds`, `Quantity` |
| `objects[]` that are people or animals | `Actors[]` in `people/placed/<name>.json`: `Serial`, `Critter` for `pid`, `Art`, `Tile`, `Position`, `Rotation`, `Carries`, `Talk` |
| `things[]`: `name`, `shape`, `at` | `Floors[].Seen[]`: `Name` (without the number behind it), `Shape`, `Place` (a row of `Scene.Places`) |
| `things[].source_serial` | `Seen[].Thing`, an identity |
| `things[].owned_model`, `authored_model`, `model` | `Seen[].Models` |
| `shapes[][]`: `piece`, `material` | `Scene.Shapes[][]`: `Piece`, `Surface` |
| `shapes[][].at`, `many.count`, `many.rows`, `many.tones` | `Place`, `Count` and `Tones`: rows of `Scene.Places` and `Scene.Tones` |
| `pieces[]`: `points`, `normals`, `uvs`, `tones`, `order` | `Scene.Pieces[]`: `Points`, `Normals`, `Uvs`, `Tones`, `Order` |
| `pictures[].file` | `Scene.Pictures[]`: `Owned` or `File` |
| `materials[].kind`, `name` | `Scene.Surfaces[]`: `Kind` (explained in `world/surfaces.json`), `Name` |
| `materials[].mode`, `alpha` | `Sides`, `Blend`, `Cut` |
| `materials[].values` of a program of ours | `Values`, under the same names |

The values that the compiler looks for by name keep their names in `Values`: `source_tiles`, `soil_color`, `repeat_meters`,
`grain_strength`, `finish_weight`, `material_tint` of the ground; `albedo_map`, `normal_map`, `texture_scale`, `source_uv`,
`finished`, `finish_map`, `finish_normal`, `finish_scale`, `finish_tone`, `tint` of walls; `surface`, `bumps`, `part`, `metres`,
`mean`, `hue`, `contrast`, `relief`, `grain`, `turned`, `base_factor`, `metallic_value` of props; `texture_map`, `normal_texture`,
`paint`, `glow`, `metal`, `grain` of fittings; `base_map`, `normal_map`, `base_factor`, `use_vertex_color`, `source_specular`,
`source_glossiness` of models from the later games. A picture among them is `{ "Picture": number }`.

A surface without a program of ours was `standard` and is `plain`:

| Then | Now |
| --- | --- |
| `albedo`, `albedo_map`, `normal_map` | `Tint`, `Colour`, `Bumps` |
| `metallic` | `Metallic` |
| `emission` | `Values.glow`, as amounts of light |
| `transparency`, `cutoff` | `Blend`, `Cut` |
| `cull`, `unlit` | `Sides`, `Unlit` |
| `uv_scale`, `triplanar`, `vertex_paint` | `Values.scale`, `Values.laid_on`, `Values.vertex_colour` |

## Who does what

| OpenNV | T4WVR |
| --- | --- |
| Content, identities, schemas, exporter, fixtures, `check` and `compare` | Reads one pinned export, turns it into ESP, ESM, BSA and NIF |
| Says what is unsupported | Says which rows it does not build yet, by identity |
| Never writes into the other project | Never edits content; sends wishes and corrections back as changes to OpenNV |

### What the other side builds

Nothing in the export is a New Vegas file. A reader that makes plugins has to build, module by module:

| Module | Taken as it is | Built by the reader |
| --- | --- | --- |
| `world` | Heights, roads, water, places of towns and sites, shapes with their surfaces, tiles that can be walked on, doors and ways out | Land and cells in the size its engine wants, textures or shaders for `world/surfaces.json`, a navigation mesh out of the walkable tiles, doors that lead somewhere |
| `people` | Who somebody is, body, clothes, face in words, placement, carried things | Records of people, faces made from those words or from the local file, head parts for our own models |
| `items` | Models as named moving parts, grips, steps and times of loading, sounds, numbers of the original | Its own model format with the same part names, its own hand movements along those steps, the balance of its game |
| `creatures` | Bodies, bones, clips with their purpose, habits | Skeleton and clips in its own format, packages that follow the habits |
| `talk` | Graph of every conversation, every script as steps, quests, shops, encounters, what a save remembers | Topics, conditions and scripts that do the same steps; whatever has no counterpart is listed there by its identity |
| `districts` | Surfaces, models and carvings of a mission, solid or not | Collision and a navigation mesh out of what is solid, interior cells for what has no sky |
| `films` | Places, camera, light, actors and sound on one clock | A player for them in a headset. The camera is a proposal there: a person must not be turned by it |
| `missions` | Everything a mission of Tactics holds, with one named record for every condition and action | A squad, its orders and the campaign around the missions |

To take over an export: run `check` on it, run `compare` against the one pinned so far, rebuild what it names, then pin the
hash of the new `export.json`. The first run needs no games: `shared/fixtures` holds a room, a film,
people, a gun and the list of steps of a Tactics mission, small enough to test a reader with. Its models are not in Git:
`scripts/Get-Models.ps1` fetches them, and the command `fixture` puts them there.

### What stays in OpenNV

Drawing (shaders, fog, distance, shadows), sound mixing, the walking of people over a map, the rules of a fight, menus, and
the runtime format of saves. The export says what they work with and never how they do it.

`shared/schemas` holds the schemas and `shared/fixtures` a small export of authored content only. Both projects run the
same check against both. Both are written by the exporter itself (`... schemas` and `... fixture`), and
`contract-tests/SharedContentProbe` fails when they no longer say what it writes. With an export, the game's folder and the
New Vegas data as arguments the same probe asks the running game's own classes and compares. T4WVR pins `export.json` by its hash. When a new export arrives, `compare` tells what to rebuild.
