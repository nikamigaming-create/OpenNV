# The cast and the scenes of Fallout 1, 2 and Tactics

29 December 2026. "Now" is read from the three finished builds, not from memory. Nobody on this page counts as done before they were seen in the game at conversation distance.

## What the builds show

| | Fallout 1 | Fallout 2 | Tactics (missions 1 to 3) |
| --- | --- | --- | --- |
| People and animals | 515 | 666 | 190 |
| Names that occur once | 92 | 107 | 19 |
| Written for OpenNV's cast, with looks and clothes | 179 | 317 | none |
| Of those, standing in the build | 117 | 127 | |
| Of the people among those, dressed as the cast says | 26 of 114 | 16 of 116 | |

Three causes explain nearly everything that is wrong:

1. **The build uses an old cast.** `worlds/classic/core.lock.json` holds 19 named people. OpenNV's list (`runtime/config/classic-cast-v1.json`) has 496, but writes them differently
   (`Wears`, `Face`, `Features` instead of `Outfit`, `FaceDonor`, `Shape`), so `people.py` cannot read it yet. Everybody else gets clothes and a face by lot. Moving that over
   puts most of group B into the right clothes in one step. **That file belongs to the helper of `worlds/classic`.**
2. **The lot is drawn anew on every map.** Torr Buckner is white in Klamath, Asian on the pasture and black in the canyon. Grisham, Davin, Jo and Balthas also change between Modoc and the farm.
   The Dragon of Chinatown is a black man in Dead Horse feathers. One script has to give one person.
3. **Whole places are missing**, and their people with them: the Brotherhood's bunker, the Cathedral, the Master's vault, the military base, the Falcon and the thieves' cellar in the Hub, Set's
   house, Vault City's inside, most of New Reno's houses, the council of NCR, Vault 13 of Fallout 2, Navarro's inside, the tanker, the oil rig.

## Group A: a model of their own

All 32 talking heads. OpenNV already has our own model of each (`runtime/assets/classic`), with a mouth that moves. None is in New Vegas yet, and they are uneven: each is judged
beside the original and reworked before it goes in. "Not there" means that the place is not built.

| Order | Who, where | Role | Now in New Vegas | What is needed |
| --- | --- | --- | --- | --- |
| 1 | **Overseer**, Vault 13 | Sends you out, throws you out | A stranger's face, a suit with 101 on the back | Heavy grey head, fringe, beard, suit 13. **The pattern** |
| 2 | **Aradesh**, Shady Sands | First town, his daughter is taken | Fitted face, a scribe's robe | Long face, bulging eyes, ear rings, coat with a braided collar |
| 3 | **Tandi**, Shady Sands | The kidnapping | Fitted face, rags | Black hair in points, pale work shirt |
| 4 | **Killian**, Junktown | Against Gizmo | Fitted face, Lucas Simms's coat | Hair on end, denim over a dark shirt |
| 5 | **Gizmo**, Junktown | Against Killian | Heavy head and suit made for him, the best so far | Judge again beside the original, then the model |
| 6 | **Harold**, Hub, then Gecko | The Master's beginning | An ordinary ghoul, twice | Head with one eye and the twig; in Gecko the tree has grown |
| 7 | **Butch Harris**, Hub | The missing caravans | Fitted face, merchant's clothes | Red face, bald front, suede waistcoat |
| 8 | **Decker**, Hub | Two murders for money | Not there | Square jaw, scar, oilskin |
| 9 | **Loxley**, Hub | The thieves | Not there | Laced leather waistcoat, slick hair |
| 10 | **Jain**, Hub | The Children's friendly face | Fitted face, scribe's robe | Purple hood with a gold rim |
| 11 | **Set**, Necropolis | Water chip | Not there | Rig of lenses on a skull that is mostly gone |
| 12 | **Harry**, Necropolis | First super mutant | Not there | Shoulder plates, a small knot of hair |
| 13 | **Cabbot**, Brotherhood | The door | Power armour, a stranger's face | Blue cap under the collar of the armour |
| 14 | **Rhombus**, Brotherhood | The paladins | Not there | Black beard, dented plates |
| 15 | **Vree**, Brotherhood | What the mutants cannot do | Not there | Shaved head, plait, glasses without rims |
| 16 | **Maxson**, Brotherhood | The way to the end | Not there | Bald, hooked nose, lines |
| 17 | **Nicole**, Boneyard | The Followers | Fitted face, leather armour | Green crest, spiked shoulder |
| 18 | **Laura**, Cathedral | The spy | Not there | Long fair hair in a brown hood |
| 19 | **Morpheus**, Cathedral | The Master's hand | Not there | Purple hood, green eyes, hollow cheeks |
| 20 | **The Lieutenant**, military base | The vats | Not there | Red glass eye, brass shoulders |
| 21 | **The Master**, under the Cathedral | The end | Not there | A creature with its own bones, four voices |
| 22 | **The Elder**, Arroyo | Your mother | A stranger's face, scribe's robe | Grey woven hood, a face like bark |
| 23 | **Hakunin**, Arroyo | The dreams | A stranger's face, scribe's robe | Skull paint, horns, bones through the ears |
| 24 | **Sulik**, Klamath | First companion | Dead Horse clothes, a stranger's face | Painted scalp, bone in the nose, teeth on a string |
| 25 | **Lynette**, Vault City | The city's price | Not there | Cropped curls, square glasses |
| 26 | **Marcus**, Broken Hills | Sheriff, companion | New Vegas's own Marcus | His older self: headset, tanks, one orange shoulder. New Vegas's is him, so this is the one case where little may be better |
| 27 | **Myron**, the Stables | Jet | Not there | Straw hair, eyes too large, clean collar |
| 28 | **President Tandi**, NCR | The republic | Not there | Row 3, sixty years later. The same eyes |
| 29 | **The drill sergeant**, Navarro | The armour | Not there | The mask with yellow eyes. No face at all |
| 30 | **President Richardson**, oil rig | The plan | Not there | A kind old man in a good suit, nothing more |
| 31 | **Frank Horrigan**, oil rig | The end | Not there | A creature with its own bones, twice as wide as a man |
| 32 | **Goris**, Vault 13 | Companion | Not there | The deathclaw in a robe, modelled, with a jaw |
| 33 | **General Barnaky**, bunkers, then Vault 0 | Every briefing, then your enemy | Not there | An old soldier; later the same head in a machine |
| 34 | **General Dekker**, bunkers 3 to 5 | Every later briefing | Not there | Another old soldier, nothing like the first |
| 35 | **Toccomatta and Gammorin**, missions 9 to 12 | The mutant war | Not there | New Vegas's mutants, one with an own head and one in command armour |
| 36 | **The Calculator**, Vault 0 | The end | Not there | A room, not a person: brains in glass that argue |

## Group B: a head, clothes and one thing that is only theirs

A New Vegas body, a face made for them, the clothes from the cast list, and the one thing. In brackets: what they wear by lot now, where it is wrong. *Italic*: the place is not built.

**Fallout 1**

- **Vault 13.** The doctor (a plain suit): white coat, a stethoscope mended with tape. The water thief: wet sleeves up to the elbow. The guard of the water: a ladle on his belt.
- **Shady Sands.** Seth (farm clothes): leather armour, a spear with one notch for each scorpion. Razlo (stained shirt): a string of dried stingers. Jarvis: a bandaged leg as thick as a melon. Ian: black jacket, the scar of the bullet he tells about. Curtis: a hat woven from his own corn. The cook: a spoon nobody else may touch.
- **Khans.** Gwen, Alya, Diana, Tolya, Petrox (all in leather by lot): Khan clothes. Gwen wears Garl's old belt twice round. Alya carries a tin cup on a chain. Diana has the only clean boots.
- **Junktown.** Lars: a whistle. Kalnor: a list of names on his forearm. Neal: a bar towel and a boxer's ears. Doc Morbid: an apron that was white. *Gretch*: a head shorter than anybody, with his saw. Gustofer: a visor. Saul: taped hands and a flower from Trish. Trish: a tray. Sinthia: the coat of somebody larger. Ismarc: his guitar, one string short. Vinnie: a skull on the jacket, painted by himself. Sherry: the same skull, scratched out. Izo: a suit two sizes too narrow. *Kenji*: one glove. Phil: torn trousers, at dog height. Marcelle: every key of the house round her neck.
- **The Hub.** Kane: a clean suit among dirty ones. Justin Greene's deputies: one badge between the two. Demetre: red sash. Keri: a clipboard. Rutger: a route tattooed on his arm. The water merchant: a full glass, always. Lorenzo: a ledger on a chain. Leon: a small bat. Lemmy: one shoe. The Hightowers: the only pressed clothes in California, and her necklace. Slappy: a bucket on his head, for the Deathclaw. Vance: a coat with too many pockets. Jacob: a different gun part for every button. Bob: a cook's hat and no answer to what is in it. Irwin: a pitchfork. Mrs. Stapleton: two pairs of glasses. *Jasmine*: a lock pick in her hair. *Cleo, Smitty*.
- **Boneyard.** Jon Zimmerman: his son's scarf. Caleb: polished armour, a dent that is not from an enemy. Miles: burnt eyebrows. Smitty: a welder's mask pushed up. Chuck: cards, one missing. Zack: price tags on himself. Katja: her crossed knives. Christine, Greg, Michael: the Blades' white stripe. Avellone: a deathclaw's hand on his pack.
- **Necropolis.** *Garret*: a doorman's cap. The leader below: a miner's lamp. *The prisoner. Larry, Barry, Gary, Terry, Sally*: New Vegas's mutants, each with another tool in the belt.
- ***Brotherhood.*** Talus: a whistle and a cane. Thomas: bare arms. Michael: a rubber stamp. Sophia: ink up to the elbows. Lorri: a bone saw with a ribbon. Kyle: one arm in a gauntlet. Mathia, Mary, Paul, Jerry.
- ***Cathedral and base.*** Dane: no hood, one eye that looks elsewhere. Lasher: a leather strap. Francis: brass knuckles under the sleeve. Doctor Wu: a cigarette behind each ear. Viola, Zark, Calder. Van Hagen: rubber boots. Vincent, Flip, Krupper, Sarah, Gideon.

**Fallout 2**

- **Arroyo** (all in Dead Horse feathers by lot): the clothes made for Arroyo. Klint: a spear held upside down. Mynoc: a rope end round the wrist. Morlis: a stick for pointing at mistakes. Nagor: a dog's collar without a dog. Lucas: hands like shovels. Jordan: two spears. Cameron: fresh paint, he dressed up for you.
- **Klamath.** Maida: a fly swatter. Ardin: Smiley's hat. Whiskey Bob: a copper coil. Sally: the nose. Slim Picket: gecko gloves. Smiley: he does not. Torr: overalls, a cow bell of his own. Aldo: nothing in his hands and both of them moving. The Duntons: one moustache, shared fairly.
- **The Den.** Becky: a price list on her apron. Fred: empty pockets, turned out. Tubby: suspenders under strain. Flick: a jacket full of other people's watches. Lara: a red scarf, and so has her gang. Joey: the locket. Anna: a white dress one can nearly see through. *Metzger, Vic, Mom, Frankie, Billy, Derek.*
- **Modoc.** Jo: a paper mayor's star. Grisham: cleaver and the apron. Davin: a comb. Miria: one good dress. Cornelius: the mark of a watch on his wrist. Farrel: a trap on his belt, shut on nothing. Karl: a bottle, and he looks behind him. Balthas: his son's shoes in his belt. *Rose, Vegeir.*
- **Vault City.** Cassidy (borrowed leather): cowboy hat, grey stubble, pills in the hat band. Joshua and Amanda: half of the same blanket each. Doc Andrew: a visitor's badge. Charlie: a day pass, expired. Ed: a brahmin's bell. *McClure, Gregory, Stark, Troy, Randal, Wallace, Skeeve, Barkus, Valerie, Moore.*
- **Gecko.** Lenny (raider armour): a doctor's coat with a sleeve too few. Wooz: a visor. *Festus, Gordon, Percy, Skeeter, Zomak*, and the Brain, a rat with a jar on its head.
- **Broken Hills.** Jacob: a list he folds away. Manson: a new miner's helmet. Phil: a bar mirror turned to the wall. Francis: one arm twice the other. Doc Holliday: a sheriff's star that is not his. *The Professor and his scorpion, Seymour, Zaius, Typhon.*
- **Redding.** Ascorti: a mayor's chain made of casino chips. Marion: the star. Doc Johnson: pliers. Lou: garters on his sleeves. Modjeska: a fan. *Marge and Dan McGrew*, in each other's colours by mistake.
- **New Reno.** Little Jesus: a knife he cleans his nails with. Miss Kitty: a cat on the brooch. Jules: a coat of a loud colour. Marjorie Reed: goggles. *Bishop, Mrs. Bishop, Angela, Big Jesus, Salvatore with his oxygen, Mason, the Wrights, Lloyd, Jimmy J, Renesco, Stuart, Eldridge, Algernon, Father Tully, T-Ray.*
- **NCR and Vault 15.** Mira: one gold tooth. Merk: a ring on each finger. Buster: his own shop sign on the back. Mikey: a lizard on the shoulder. Vortis: a chain he does not hide. Rebecca: chalk. Zeke: a hand-drawn deed. Chrissy: a blue ribbon. *Gunther, Elise, Dumont, Westin, Dusty, Dr. Jubilee, Dr. Henry, Darion.*
- **San Francisco.** The Dragon: white, barefoot. Lo Pan: black, with shoes. Lao Chou: a gun taken apart on a cord. Dr. Fung: needles in the lapel. Mai Da Chiang: silk over armour. Matthew: a coat over the armour that hides nothing. *Ken Lee, Meyers, Badger, Chip and his scar, AHS-9, Dave Handy, Crockett.*
- **Navarro and the rig.** Chris: a petrol cap on a string. *Schreber, Xarn, K-9, Quincy, Raul, Granite, Bird, Murray, Martin, Curling.*

**Tactics.** The original has 268 small portraits, recruits and stand-ins included. Now: raiders and tribals by lot, and four recruits of our own.

- **Missions 1 to 3.** Horus: Charon's chair on his back. Charon: a brahmin's horn as a stick, and the same man in both missions. Hawkeye the shaman: a mirror from a car. Lieutenant Farsight: a pad of forms. Stitch: thread between the teeth. Cypher: he looks at the river. O'Reilly: a crown cap for each man he drank under the table. Ripley: rope marks. Nanuk: a coat for snow. Bo, Daisy, Jesse, Luke: one family, one nose. Diesoon: a calculator that is only a case.
- ***Bunkers.*** Octavius, Caligari, Arugula, Hassan and Foletto: five quartermasters, one rubber stamp handed down. Celsius, Jeffrey, Timothy, Blythe, Hyland. Pilot Christian. Kerr. Shauri and Tiduk.
- ***Later.*** Philip the librarian; Dhal and Chevron; Mayor Eastwood, Warden Felix, Duff, Gorgi, Evita; Emperor Daarr and the Matriarch; Mayor Avellone, Withers, Presnell, Carino; Burke, Solo; Defcon; Roshambo; the Barretts, Mayor Levis, Angry Rick; Jake and Noelene; the Dudleys, Ma Baker, Don Vincenzo; the four of Cheyenne; Percy, Lancelot; Maximus.

## Group C: clothes right already

The clothes are the right ones. The face is mostly still by lot and stays, unless one of them is met often.

- **Fallout 1.** Theresa, Lyle and Cindy (as soon as the number on the back is 13), Katrina, Garl, Andrew, Tycho, Dogmeat, Rutger, Sheriff Greene (a hat is missing), Beth, Doctor Thorndyke (glasses are missing), Julio, John at the gate, Darrel, Razor, MacRae, Sammael, Gabriel.
- **Fallout 2.** Ardin Buckner, Lara, Joshua, Balthas, Smith, Steve, Melinda, Stanwell, Caminetto, Lo Pan, and the animals Laddie and Bess.
- **The nameless** (84 peasants, 40 guards and so on) stay as they are.

**Found on the way.** Everybody in Vault 13 wears New Vegas's Vault 101 suit. Nobody in the build is named "Overseer": it says "Vault Overseer".

## The scenes

The originals told these moments in films, talking heads or a page of text. **In the three builds none of them exists.** The new ones are played by the game's own people in the game's own place.

| Order | Moment | The original | What we show now | Our scene |
| --- | --- | --- | --- | --- |
| 1 | **Fallout 1, the start** | Film: the Overseer in his chair, 30 seconds, you never see yourself. Then the cave | The truck burns, one wakes in the cave | The Overseer, in his room, sends you out. The door shuts behind you. Then the cave |
| 2 | First return to Vault 13 | He talks, a box of text | Nothing | He counts the days on the wall and is one off |
| 3 | The water chip | He talks, then sends you out again | Nothing | The pumps start. Nobody cheers, because nobody was told |
| 4 | The vats go up | Film, the base explodes | Nothing | The Lieutenant's last order, to nobody |
| 5 | The Master | He talks, one of four voices at a time | Nothing | The corridor first, then he |
| 6 | The Cathedral falls | Film | Nothing | Seen from the hill, with the Children singing until it stops |
| 7 | You are dipped | Three films, a bad end | Nothing | From inside the glass |
| 8 | Fallout 1, the end | Film: thrown out, you walk away | Nothing | The same door as in 1, the same place to stand, the other way round |
| 9 | Fallout 2, the start | Film: the Elder, then the temple | Drum fire, one wakes | The Elder at the fire, the suit held up against you to see if it fits |
| 10 | The suit | Film | Nothing | It does not fit |
| 11 | Hakunin's dreams | Four films | Nothing | He stands in the room one is in |
| 12 | Arroyo is gone | Film | Nothing | One walks through it. No camera at all |
| 13 | The tanker, the rig, the end | Three films | Nothing | Horrigan's last talk is the scene |
| 14 | Tactics, briefings | A general's portrait and voice | A message box by Corporal Stroud | The general at a map table, the squad round it, another small thing wrong each time |
| 15 | Tactics, the end | Four films, one for each way | Nothing | The Calculator's room, and what one did there |

Towns and people get their fate told at the end of 1 and 2 in slides. Those need the endings to work first, so they come last.
