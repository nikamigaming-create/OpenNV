# Local handoff

## Work board · 29 December 09:10 UTC

| Row | Work | Who | Current result | Next check |
| --- | --- | --- | --- | --- |
| 5 | Standalone orders | Squad helper | 🟢 Three actors took orders in a diagnostic | Control, combat and menu |
| 6 | Inspector | Coordinator | 🟡 Helper merged, 9 tests passed | Terrain and alternate room rays |
| 7 | Room and stop | Coordinator | 🟡 Menu and locker worked, TTW stalled | Companion and station quest |
| 8 | Crew quarters | Coordinator | 🔵 Draft | Wire up doors and test walking |
| 9–10 | Ring and Funhouse | Queue | Waiting | Access from vault and stop |
| 12–14 | Package, opening and story | Queue | Waiting | Flat package, opening and scene |
| 1–4, 11 | Classic rebuilds | Blocked | Not proven | Source material unavailable for this use |
| 15–16 | Headset and runtime | Deferred | Not started here | Follow handoff order |

## Evidence and changes

## 29 December — Map choices and inspector

ed356315 corrects the stale first map reference in three tests. Both the existing and rebuilt plugins use C5A for Mojave and C5B for Capital. A live TTW query verified C5B has base 9A1. One New click went unanswered. With the menu cursor moved clear and 65 seconds to settle, New and Yes entered the vault dressed. The first trial selected the wrong label, then the corrected Capital activation stalled at frame 11059 until cleanup. Vault 101 start **not proven**. Rerun the private command below with `origin --target ttw` instead of locker. The extra startup delay is a precaution, not an established cause.

Inspector 7197beb9 integrated in 73e2d720. All nine tests passed again. `worlds/inspector/check.py` takes a private data directory and plugin. Exit 1 reports open findings. It checks geometry only. Temporary inspection data removed. No changes to existing inspector results. Local game-wire sources match tracked copies.

## 29 December — Room menu and locker, row 7

OpenNV 93422226 and controls 7a1dab8 on asterisk/next. Run the private preflight in local/cast-runtime, then from the main checkout in Git Bash run
`bash local/bench/lane.sh 7 5 python -B -u local/game-wire/private_run.py locker`.
The test uses the separate flat capture slot and portable test kit, with a new game directory, private desktop, copied settings and empty saves. The first attempt refused conflicting save paths. Both copied INIs now select private saves.

Observed in plain New Vegas with the existing hall build. After diagnostic entry and equipping the slip, the actual My room buttons changed the disabled markers to 1/0 for Vault 101 and 0/1 for Mojave. Take me somewhere led to the room. Locker contents went from 37 to 46 after saving and returned to 37 on disk reload. Scripted deposits and console save/load. Ordinary play and visual appearance **not proven**. Scratch removed. New local sources mirror worlds/vault/game-wire. The old bulk sync deletes the source directory, so only named files are synced.

Both checkouts branched from their handoff tips. Existing furniture imports left alone. Classic game rebuilds (1–4 and 11) **not proven**, outside this run's permitted scope. Standalone squad orders and inspector checks underway. D drive has 8.2 GiB free, under the 30 GB limit for long exports and filming. No films or long exports. No existing files removed.
