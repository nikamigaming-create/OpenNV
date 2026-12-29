# Local handoff

## Work board · 29 December 12:42 UTC

| Row | Work | Who | Current result | Next check |
| --- | --- | --- | --- | --- |
| 5 | Standalone orders | Squad helper | 🟡 Helper observed 20 stair crossings, 10 crouched | Independent run and combat |
| 6 | Inspector | Inspector helper | 🟡 Stop 61 → 23 warnings, arcade 8 → 7 | Review doors and table collision |
| 7 | Room and stop | Coordinator | 🟡 RobCo camera, seven physical counters, full reader and pickup in simulated RT | Confirm persistence through real transfer and ordinary controls |
| 8 | Crew quarters | Coordinator | 🟡 Six crossings, three floors walked, slept and resumed same order | Doors and unassisted travel |
| 9 | Fighting ring | Coordinator | 🟡 Return confirmed after both scripted endings | Natural fight, then a person at the controls |
| 10 | Funhouse | Coordinator + arcade helper | 🟡 Repaired all three, scored on two after reload | First score on main table, gallery |
| 12–14 | Package, opening and story | Coordinator + helpers | 🟡 56s of the RT opening with six verified lines | Incident, first arrival, both quests, return and extended film |
| 1–4, 11 | Classic rebuilds | Blocked | Not proven | Source material unavailable for this use |
| 15–16 | Headset and runtime | Deferred | Not started here | Follow handoff order |

## Evidence and changes

## 29 December — Working switches and film through pickup

I ran the first-issue desk on the private flat copy and simulator. The xNVSE compiler rejected iMod, fCos and fSin as variable names in four otherwise passing helper scripts. I isolated the first bad line of each in the live compiler. All four compiled after renaming. The live flat desk showed six on the first amber score and four points remaining. A real camera now frames the live head in an authored brass and teal housing with four page lights. The native face controls own changes. The hood follows the actual screen origin, 80 units in flat mode and 60 on the simulator. A dark physical panel closes over the keys during exposure. No stock casing in the recorded insert. The card reader now includes the entire print and its dismissal button in stereo.

I watched the 56-second private cut `outputs/asterisk/across-america-license-rt.mp4` and checked its decoded sound. 1,344 frames at 1080p24, 48 kHz stereo. All six cues in order, correlations .989, .990, .995, .975, .994, .974. I rejected a slow camera take with 108 repeats. Setting internal resolution to 75% in the temporary worker gave 1/346, 3/364 and 3/323 repeated frames on the three later takes, complete game sound, and DXR 1.1. Face, score bank, points spent, handle pull, paper feed and pickup were visible. The carried scores matched the actor. All three exits were held before pickup and released after it. The raw portrait still shows a tiny rim at the upper right. FirstShift predates the counter rail. Its three cues were directed. The later three were caused by desk actions. The edit omits pauses, a native confirmation and a lens change together with their audio.

This is a directed game run from an isolated New fixture. Unassisted play, complete route, two quest starts and film through arrival are **not proven**. Desk users can cycle a number back to one to reclaim points. This is my choice of control behavior. I reviewed and reran the helper geometry, report, rocker and script tests. A script simulation alone misses actual compiler collisions.

## 29 December — First Shift, 18 seconds of the opening

The local preview `outputs/asterisk/across-america-first-shift.mp4` shows the private TTWVR right eye moving from the dispatch floor to the physical cabinet, the driver entering Frankie West and the lens prompt. I viewed the frames, listened to the game recording and checked three successive cue matches at .989, .990 and .995. 428 frames at 24 fps, 1920 x 1080, 48 kHz stereo. I removed an overshoot during the keyboard transition with its matching audio. The voice calls and controls in this take were directed through the test wire. Automatic timing, an ordinary player, the trip and the full film are **not proven**.

The studio core on the verified local 1.3.1 stack restored room motion. At the same camera position I compared cold starts with RT on and off. The composite ran with DXR 1.1, the lamp cast soft shadows and the mean absolute channel difference was 22.53. The teal panel went from 61 to 117 and the floor from 192 to 118. The camera turned toward the crew door, moved closer and entered the cab. A separate run printed Frankie's image on the physical card with 6/6/6/6/6/5/5. A narrow reader clipping fault disappeared after a live change to the parent bounds. The production reader needs that change checked.

Direction now calls for one bespoke camera and seven working counters on the same cabinet. Receiving the card and keys should open two independent investigations in every arrival. The photo and scores identify the driver, while the keys and roadside evidence lead to Fleet 77. I chose working titles Who Am I? and Where's My Truck?

## 29 December — Moving picture and game-only radio test

Controls 27786bb incorporates the cursor correction tested in a private flat room. The helper reported a clean portrait with the cursor back on screen and distinct photos after an appearance change and reload. The studio build now includes the guarded head and face refresh from 7a86ec4. I built and ran its synthetic feed checks. Before the refresh the simulated JPEG showed the rim of the mirror and a shoulder. The flat card works. The simulator's MessageMenu also cuts the card down to a strip. Both studio corrections **not proven**.

The radio from 593d742e played the 21-line library's dispatch, plate and lens cues with the machine switch, printer and shutter in a private TTW process. Used the new test save created through New, 30 Hz simulation, 24 fps final right eye and the game process tree's float loopback only. I decoded the 301-frame test. Sound coverage 100 percent, four repeated frames, picture clock p95 18 ms. Wren matched at 0.183, 4.713 and 8.183 seconds with normalized similarities 0.976, 0.900 and 0.970. The test was retired. A previous take had a long gap. The recorder now allows a short audio lead and tail. Added a regression for accepting a stale first timestamp in the sound alignment.

Both ends of the 1.3.1 renderer reported DXR 1.1. The moving sample followed a DLSS fallback. With unmodified output the room often stays frozen even after the cell changes. Headset motion and real game sound verified separately, **not proven** as a ray-traced showcase. Checking the local project's alternate DLSS copy and comparing native lighting on and off. No installed headsets, settings or saves used. Original road hazards 7a4bc483 integrated for testing, still **not proven** in game.

## 29 December — The card in the slot

OpenNV 37998e83, controls e705c41. Two complementary runs. First, selected New in the private flat game. Saw a dressed driver facing the lit machine and the name-plate prompt. Refused an early print. Tested the three locks, name, face and tester, then saved with the signed card in the tray. Picked it up, loaded the private save, verified empty inventory, an unchanged portrait digest and the card restored and usable. All three exits stayed held until pickup, then opened. One inventory card after inspecting. That build still used the wrong texture directory. The menu printed an error on the missing paper.

Second, after correcting the texture path and allowing the actual power-of-two GPU surfaces, used a room jump to repeat the complete application. Looked down at the real tray in the running game. The print showed Frankie West, the driver's face, seven scores and a truck. The pickup view showed the same data, now centered over one dismissal action. The numbers were 6, 6, 6, 6, 6, 5, 5. Used a scripted correction to move a point in the native tester then cancel. Both saved scores and actor values held. Kept the two requested flat diagnostic pictures under outputs/asterisk, outside Git. Seven synthetic checks passed. A small amber cursor is visible inside the photo. The helper independently observed two characters, an empty save and the original face after an appearance change. My own replay of that last case and ordinary input **not proven**.

The 1.3.1 studio build opts into portrait support only for the approved x86 simulator. In the private New sequence menus advanced, but the room remained fixed, face was absent and the card clipped. On and off after in-process reload yielded nearly identical light. The host and client log DXR 1.1 as ready. Shadow evidence and a moving shot **not proven**. Next try a new launch using only the isolated pre-issue save created for the test. No user's save is an input. Reviewed Wren's 21 original voice takes, including 18 generated on the local studio for the machine, both road choices, the Capital, and nonhuman characters. An adapter saw no DirectSound events even on control sounds. Testing an original in-game dispatch player and process-only sound capture.

## 29 December — Physical desk, diagnostics and renderer

Private flat room jump, no conventional creation dialog. Activated the real references by script. The print lever refused a blank application. Entered Frankie West at the name plate, opened the native face menu from the lens, then the native tester from the first rocker. Draft 6, 6, 6, 6, 6, 5, 5 left the underlying seven fives untouched until pulling the red lever. The saved name, race, scores and actor then agreed. The portrait signed 8,655 characters in 10 chunks. The slot reached its pickup position. Inventory zero, all three exits held. Activation of the card gave one item and released all three exits. A second first issue was refused. Accepted a scripted identity check, inspected from inventory, then saw one item and the same story choice. **Not proven** from New, by normal input or across a tray reload. The printed card's two GPU textures actually measured 128 by 256 and 2048 by 1024. The overlay displayed all seven scores but the portrait reported -17. The portrait helper independently observed byte-identical stored data after an appearance change and a save reload. This is not visual proof.

The first private TTW room jump with the verified 1.3.1 package reported DXR 1.1 and DLSS Ray Reconstruction, with 271 composed frames in four seconds. Viewed the actual 1920 by 1080 right eye. The machine, lit bulbs, switches, lever, map and hands were visible. An independent tracing-off frame was all black, rejected. A matched lighting pair and game sound are required before a showcase. Added an exposure gate. No film accepted. No real headset. New launcher protection in the controls repository at f44812e only runs for the explicitly isolated renderer.

The squad helper reported twenty stairs traversals including ten crouched and no orders left after release. My check of the live tail confirmed progression and the final counts. Independent replay **not proven**.

## 29 December — RobCo machine and opening film

The driver's first interaction is now intended to be a machine. Collect the printed license from its slot before leaving. The picture is the driver at issue, kept on the carried card even after a later change of face. Inspection alone never unlocks a rewrite. Explicitly requested a full ray-traced opening with sound. Synthetic art is original stock, never proof of an in-game portrait.

In the private flat worker I entered Frankie West through the game's input field, inspected the reusable license from inventory, and read back the seven overlaid fields. These were diagnostic setups. In a separate room jump the plain tester returned 35. Repeated with the native 40-point setting, used the control buttons and observed the tester close with 6, 6, 6, 6, 6, 5, 5. The physical model passed all five offline checks covering eleven controls. Activation, a signed photo on a real card, a blocked exit and the continuous opening **not proven**.

Verified a local project renderer package and simulator configuration, then reran seven staging checks. The approved copy is for disposable workers only. Film acceptance needs the composed right eye, observed hardware ray tracing, a matched lighting control, process-only game audio with music disabled, correctly timed voices and a played-back local clip. No headset claim. The two direct sound trials reported zero voice events. Live dialogue and RT **not proven**.

## 29 December — First issue in the game

4213b81b. Corrected an invalid name substitution in the two license scripts. In a private flat New Vegas run, selected New and Yes using the menu buttons. The driver in the room was dressed. The first license appeared automatically. The base was seven fives. Chose Luck, shared out the other four points, moved one from Strength to Agility, then signed. The base stayed unchanged until signing. The resulting scores in order were 5, 6, 6, 6, 5, 6, 6. The game supplied the default name Courier. A second issue was refused. A read-only recognition scene accepted. Canceling a correction left the existing record and character alone. Saved, signed a change, reloaded the saved game and got the original row and name back. Choosing “Something's off” left all values alone. No key or inventory shortcut. A separate jump to the room skipped creation and generated an unnamed driver, so that diagnostic is insufficient for an identity claim. Custom name, portrait, native opening, outside witnesses and normal input **not proven**. The private game, save and checks were removed after each test.

The local dispatch voice branch uses an original Qwen voice. Listened to all three takes individually and heard every scripted word clearly. Reran four studio tests in the existing studio environment and six capture checks including the AAC round trip. In-game sound and ray tracing **not proven**. No showcase file. A compatible isolated renderer has not been identified.

7e0a4609 lowered the lamps, added the repair and score trial and replaced an extra art copy with read-only links. Four Funhouse tests passed. Removed nine archived, superseded July installers (739 MiB). Kept the newest flat and VR pair. The NeonDeduction editor was live, so its four intermediate packages were left untouched.

## 29 December — Cleanup, license and story direction

The user authorized removing redundant builds, historical exports and backups on both drives. Keep one working build, source, required inputs, recipes, personal data and unique history. Do not download another backup or treat a partial cloud inventory as proof. Other cleanup sessions handle their own projects. The old route-2077 Flat export released about 141 GiB. Its profile links now point at incomplete output and require a rebuild before that old profile is used. The separate current working build and original inputs remain. Also removed old automatic capture data (13 GiB), superseded diagnostics and intermediates (1.44 GiB), the extra test hall (269 MiB), superseded UnColor builds (2.73 GiB), six identical numbered downloads (364 MiB) and 30 superseded Nikami Git bundles (2.82 GiB). Retained six with history outside current refs. At 10:20 UTC the drives had 193.1 GiB free on D and 92.4 GiB on C across sessions.

The user wants an Across America driver's license first. Story scenes may show it for identification or expressly permit a correction. No hotkey. Preserve identity and help avoid a second character setup. For the human surrogate opening another person must read the old card and complete the replacement. A surviving adult, a revived driver, a ghoul and a super mutant need plausible and distinct journeys. Hijacking, wreck, cryostasis and surrogate are proposals. Discover the way home, then travel without replaying creation. Prove the script changes, voice timing and branches before making a ray-traced film with game sound. All of this is **not proven**. Two functions in the first license test failed to compile. The isolated room itself previously loaded from New. The voice pilot has three original local clips. No in-game playback yet.

The arcade session after rebuilding and repairing all three cabinets scored 173250 at Scrap Boxers and 129800 at Night Haul. Eight caps back on the first, one on the second. The main table opened but gave no new score before the time limit. Lowering the lamps reduced the combined room warnings by one. Appearance and remaining collision issues are **not proven**. The squad helper reports the driver survives and three armed crew register on the boat, but forward movement is **not proven**.

## 29 December — Field report and geometry review

The requested one-page status report is in outputs/asterisk/open-nv-status.pdf and .png, timestamped 09:47 UTC. Original diagram, no game picture or sound. Its local generator is local/asterisk_dispatch.py. The squad helper reported all three members passing 20 stance and fire cycles. Miami still failed after resetting the driver's fall counter. The first roster check refused a sixth soldier correctly but failed a stance assertion.

The arcade timers measured from one shared start, so 3830 ms is the time through the third cabinet. A separate helper build spreads the load across frames. The optional arcade patch raises the room's inspector warnings from four to eight. Both lamps sit above the ceiling, so the next test build moves their mounts from 279 to 224 and the sources from 202 to 162. The regression failed at the old height and passed after the change. In-game appearance **not proven**.

## 29 December — Funhouse in one session

be8c294c. Fresh hall plus FCPinball.esp, the helper's local DLL and FCArcade.esp. In plain New Vegas, `arcade_trip` entered through the stop hatch and found all three machines broken. Each refused activation without parts. Supplied two of each part by script, activated again, checked one left of each, zero caps charged, and marks 100 → 110 → 111. After each repair tried the breaker. Its marker, both visitors and both lamps remained disabled until all three machines worked and the switch was used. Saved in the private profile, returned through the exit and reloaded from disk. All three marks survived. First test operated the switch again after reload. A repeat will check without doing that.

The DLL reported zero missing models, build times 93, 612 and 3830 ms and a 58.75 fps sample once in the room. Cold entry still stalls. Four inspector warnings before the optional overlays. Eleven automated room, ring and stop checks passed. Ordinary scavenging, light appearance, guest behavior, complete rounds and the no-patch case **not proven**. No media retained. Assumptions are the suggested nine junk items, a manual breaker and two guests.

## 29 December — Wake-up fix

1206b02d. The radio now stores the prior package and restores it if the crew member still has the rest order. With the squad helper's test build, `crew_walk` measured all six follower crossings, all three floor walks and sleep 2 → 3 → 0. The package before and after was the same travel order. Moved the player to give the actor a clear target on the opposite side when already near one goal. These were in-game diagnostic instructions to a temporary teammate. Automatic wake on leaving, physical controls and ordinary play **not proven**.

## 29 December — Second ring run and first station check

Repeated the vault trip with the load-order fix. Observed the ring, +25 and −25 caps on forced endings and return to the vault. The crew radio test reached sleep states 2 and 3, then 0 on wake, but the previous order was lost. Testing a fix. Standalone orders at ff859670 await review. The Miami driver died on the boat. The squad helper measured a fall while seated and is retesting.

The station diagnostic placed the player near the original entrance. The stop appeared and Dot was nearby. The original quest stayed at 0, the station door was enabled and activation returned. The test did not observe the expected interior within 20 seconds. Conversation and quest **not proven**. The Quest and Capital checks both use diagnostic shortcuts.

## 29 December — The crew floor and the optional ring

7b034906 adds an entrance on the south wall of the vault, east of centre. The mess leads to four bunks and a crew radio. The older crew door still goes to the player's room. In a fresh profile the test recruited Tully temporarily, activated six doors and checked both actor cells. All six crossings worked. After widening the bedroom aisle, observed travel on all three floors. First radio trial found no teammate. Corrected the NPC filter, retest pending. Three synthetic checks pass. New room rays reported the door backs, one in the barracks and two in the mess. The vault reported 24, including old signs and lamps. Ordinary player traversal **not proven**.

76734663 adds the opposite south door only when the optional patch is loaded. From local/map-world use `python -B ring_link.py hall/OpenNV.esp ../ring/mod/FCRing.esp new-folder` with the rebuilt hall. Load FCVaultRing.esp after both. Three tests pass. In the running game the slip set the speaker mask to 15. The bell started two fights. Scripted endings gave +25 then −25 caps. The return door reached the vault. The first check assumed the wrong load order and could pass before movement. Observed the actual cell changes separately and switched the test to resolving destinations by plugin. Keyboard, gamepad, complete voice playback and ordinary wins **not proven**. No film.

Local scripts mirror worlds/vault. Test with `crew_walk` or `ring_trip` and `--hall` pointing to a fresh build. Crew walk needs the squad helper's module. The existing local/map-world/hall and local/ring/mod are untouched.

## 29 December — Yard, ridge and bedroom geometry

43f067d9. Rebuilt hall in local/asterisk-build using a scratch copy of stop.py so the previous walked.npz remained untouched. Changed the fixtures and decorations in local/map-world and the tracked copy. Two terrain tests pass. The inspector counted 38 stop findings after grounding and 23 after adding rockfall on the outer rim. No walk-off, edge visibility or floating findings remained. The two end road slabs extend beneath the slide. Open backs, collision differences and vegetation still need inspection. The bedroom has one door warning and the alternate layout adds one chair warning. Static checks only, ordinary play **not proven**.

TTW repeat with origin confirmed New, Yes, dressed in the vault and Capital base 9A1. No response to activation within six seconds. No evidence of arrival. The first helper squad diagnostic observed three actors following separate orders at the stop and regrouping. No claim for a mission or unassisted play.

## 29 December — Map choices and inspector

ed356315 corrects the stale first map reference in three tests. Both the existing and rebuilt plugins use C5A for Mojave and C5B for Capital. A live TTW query verified C5B has base 9A1. One New click went unanswered. With the menu cursor moved clear and 65 seconds to settle, New and Yes entered the vault dressed. The first trial selected the wrong label, then the corrected Capital activation stalled at frame 11059 until cleanup. Vault 101 start **not proven**. Rerun the private command below with `origin --target ttw` instead of locker. The extra startup delay is a precaution, not an established cause.

Inspector 7197beb9 integrated in 73e2d720. All nine tests passed again. `worlds/inspector/check.py` takes a private data directory and plugin. Exit 1 reports open findings. It checks geometry only. Temporary inspection data removed. No changes to existing inspector results. Local game-wire sources match tracked copies.

## 29 December — Room menu and locker, row 7

OpenNV 93422226 and controls 7a1dab8 on asterisk/next. Run the private preflight in local/cast-runtime, then from the main checkout in Git Bash run
`bash local/bench/lane.sh 7 5 python -B -u local/game-wire/private_run.py locker`.
The test uses the separate flat capture slot and portable test kit, with a new game directory, private desktop, copied settings and empty saves. The first attempt refused conflicting save paths. Both copied INIs now select private saves.

Observed in plain New Vegas with the existing hall build. After diagnostic entry and equipping the slip, the actual My room buttons changed the disabled markers to 1/0 for Vault 101 and 0/1 for Mojave. Take me somewhere led to the room. Locker contents went from 37 to 46 after saving and returned to 37 on disk reload. Scripted deposits and console save/load. Ordinary play and visual appearance **not proven**. Scratch removed. New local sources mirror worlds/vault/game-wire. The old bulk sync deletes the source directory, so only named files are synced.

Both checkouts branched from their handoff tips. Existing furniture imports left alone. Classic game rebuilds (1–4 and 11) **not proven**, outside this run's permitted scope. Standalone squad orders and inspector checks underway. D drive has 8.2 GiB free, under the 30 GB limit for long exports and filming. No films or long exports. No existing files removed.
