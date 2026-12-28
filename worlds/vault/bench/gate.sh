# gate.sh: every check on the last commit, in a checkout of its own, so that work here can go on.
cd /d/code/OpenNV && git -C local/gate checkout -q --detach codex/opennv-unified && git -C local/gate log --oneline -1
sed 's#^cd /d/code/OpenNV;#cd /d/code/OpenNV/local/gate;#' local/bench/checks.sh > local/bench/out/checks-gate.sh; bash local/bench/out/checks-gate.sh
