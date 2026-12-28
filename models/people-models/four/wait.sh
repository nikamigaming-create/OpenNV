#!/bin/bash
# wait.sh <file> <older>: until the first is newer than the second, or nearly three minutes have passed
for i in $(seq 1 17); do [ "$1" -nt "$2" ] && { echo there; break; }; sleep 10; done; date +%H:%M
