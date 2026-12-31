# Radio along the Wastes

**Tulsa Exchange is the midpoint. Its regional relay plays 50% Mojave and 50% Capital programming.** The same mix applies arriving from either coast, on the bypass and at the mail-depot dead end. A westbound driver hears the transition in reverse. These are content-selection shares in the proposed regional relay, measured by segments. Songs, spoken shows and announcements can have different lengths.

| Region | Mojave | Capital | What the driver hears from the road |
| --- | ---: | ---: | --- |
| Goodsprings / Sandy Valley | 100% | 0% | Mojave programming; the freight yard breaks in with storm warnings. |
| Kingman | 90% | 10% | The motor court picks up its first relayed eastern programs. |
| Albuquerque | 75% | 25% | Depot receivers carry a regular block from the east. |
| Amarillo | 60% | 40% | Either coast can turn up as the elevators come into view. |
| Tulsa / Ozarks | **50%** | **50%** | Two feeds trade equal numbers of slots in either direction. |
| St. Louis / Louisville | 35% | 65% | Eastern shows take the larger share across the Mississippi. |
| Charleston / Shenandoah approach | 15% | 85% | Occasional western programming comes in through the rail relay. |
| Shenandoah / Capital gates | 0% | 100% | Capital programming at both eastern exits. |

Use an authored relay entry on the native station selector. A manually tuned station stays selected under normal reception rules. Radio off stays off. Support car knobs and the Pip-Boy station list with one audible radio source at a time. In the content pool, favor Radio New Vegas / Mojave programming in the west and Galaxy News–era programming in the east. Use local relays, original station IDs and voices, and only material available and cleared for this use. Respect the player's quest state when choosing news; substitute a region-appropriate neutral program when a story item or station is unavailable. Package original material and references to locally installed content where supported. A user's other installed stations remain available through normal manual tuning.

In Tulsa shuffle pairs containing one program from each eligible coast. Persist the other half of the pair, station preference and last completed segment across stow, reload and direction changes. While both feeds are available each completed pair is exactly 1:1, including short drives. Elsewhere shuffle 20-slot blocks at the table's weights. Rebuild the future queue when entering a different reception region, finish the current segment before switching, and keep the previous selection when briefly crossing back and forth at a junction. If an entire program pool is unavailable, play the available side and report degraded coverage in QA. Original road-condition bulletins sit between programs and are counted separately. A repaired bridge can get its own bulletin once; crossing the approach repeatedly does not replay it.

The installed data contains RadioNewVegasTA and RadioGalaxyNews talking activators. The branch's vehicle radio currently queries player.GetAvailableRadios, inserts RNVTARef as a fallback and calls SetNPCRadio on the vehicle. That code has no regional mix or guaranteed end-of-track handoff. Prototype the relay as a native GECK radio quest with authored program boundaries; verify available sound and dialogue playback from locally installed masters and vehicle/Pip-Boy ownership before integration. Limit any special fallback to this optional campaign relay and the new worldspaces. Test with a custom station and another weather/radio plugin enabled.

Acceptance: complete ten pairs in Tulsa from each direction (10 Mojave and 10 Capital segments per run), save after an odd segment, reload, and hear its partner. Try the same loop on both routes with radio off, manually tuned and relay selected. Cross while a song plays, switch between car and Pip-Boy, restore yard power and check for a single bulletin. Run with early-game D.C. news locked, then with a relevant quest complete. Confirm no doubled audio and measure actual airtime separately from selection fairness.

The Long 15 author describes an authored worldspace and a station with a DJ responding to quest choices. Limited GNR Radius documents location- and quest-dependent reception. Both support design choices here. Neither establishes an existing 50/50 feature. [Long 15](https://www.nexusmods.com/newvegas/mods/94306) · [Limited GNR Radius](https://www.nexusmods.com/newvegas/mods/99357)
