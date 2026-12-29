# Local handoff

## Work board · 29 December 09:43 UTC

| Row | Work | Who | Current result | Next check |
| --- | --- | --- | --- | --- |
| 5 | Standalone orders | Squad helper | 🟡 Orders and equipment swap worked. Boat fall killed driver | Check seated fall fix and combat |
| 6 | Inspector | Inspector helper | 🟡 Stop 61 → 23, room 3 → 1 open rays | Inspect optional patches together |
| 7 | Room and stop | Coordinator | 🟡 Menu and locker worked, TTW stalled | Station door missed destination |
| 8 | Crew quarters | Coordinator | 🟡 Six crossings, three floors walked, slept and resumed same order | Doors and unassisted travel |
| 9 | Fighting ring | Coordinator | 🟡 Return confirmed after both scripted endings | Natural fight, then a person at the controls |
| 10 | Funhouse | Coordinator + arcade helper | 🟡 3 of 3 repaired, lamps and guests enabled, reload survived | Play all three after reload and reduce first-entry stall |
| 12–14 | Package, opening and story | Queue | Waiting | Flat package, opening and scene |
| 1–4, 11 | Classic rebuilds | Blocked | Not proven | Source material unavailable for this use |
| 15–16 | Headset and runtime | Deferred | Not started here | Follow handoff order |

## Evidence and changes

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
