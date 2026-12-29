# Local handoff

## 29 December — Room menu and locker, row 7

OpenNV 93422226 and controls 7a1dab8 on asterisk/next. Run the private preflight in local/cast-runtime, then from the main checkout in Git Bash run
`bash local/bench/lane.sh 7 5 python -B -u local/game-wire/private_run.py locker`.
The test uses the separate flat capture slot and portable test kit, with a new game directory, private desktop, copied settings and empty saves. The first attempt refused conflicting save paths. Both copied INIs now select private saves.

Observed in plain New Vegas with the existing hall build. After diagnostic entry and equipping the slip, the actual My room buttons changed the disabled markers to 1/0 for Vault 101 and 0/1 for Mojave. Take me somewhere led to the room. Locker contents went from 37 to 46 after saving and returned to 37 on disk reload. Scripted deposits and console save/load. Ordinary play and visual appearance **not proven**. Scratch removed. New local sources mirror worlds/vault/game-wire. The old bulk sync deletes the source directory, so only named files are synced.

Both checkouts branched from their handoff tips. Existing furniture imports left alone. Classic game rebuilds (1–4 and 11) **not proven**, outside this run's permitted scope. Standalone squad orders and inspector checks underway. D drive has 8.2 GiB free, under the 30 GB limit for long exports and filming. No films or long exports. No existing files removed.
