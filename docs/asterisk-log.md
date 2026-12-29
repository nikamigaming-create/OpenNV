# Local handoff

## Work board · 29 December 09:27 UTC

| Row | Work | Who | Current result | Next check |
| --- | --- | --- | --- | --- |
| 5 | Standalone orders | Squad helper | 🟢 Orders and body swap worked in diagnostic | Combat and Miami |
| 6 | Inspector | Coordinator | 🟡 Stop 61 → 23, room 3 → 1 open rays | Check doors and collisions |
| 7 | Room and stop | Coordinator | 🟡 Menu and locker worked, TTW stalled | Companion and station quest |
| 8 | Crew quarters | Coordinator | 🟡 Six crossings, three floors walked | Radio sleep and wake |
| 9 | Fighting ring | Coordinator | 🟡 Scripted win and loss, speakers unlocked | Recheck return and wait for human controls |
| 10 | Funhouse | Coordinator + arcade helper | 🔵 Room and repair controls in progress | Three machines in one session |
| 12–14 | Package, opening and story | Queue | Waiting | Flat package, opening and scene |
| 1–4, 11 | Classic rebuilds | Blocked | Not proven | Source material unavailable for this use |
| 15–16 | Headset and runtime | Deferred | Not started here | Follow handoff order |

## Evidence and changes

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
