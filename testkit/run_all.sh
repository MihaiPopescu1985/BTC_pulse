#!/usr/bin/env bash
# Run the whole test kit.  Usage: run_all.sh PATH/TO/crawl
set -u
CRAWL=$(realpath "$1")
KIT=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); FAIL=0
# The datagen checks import the package, so they need the interpreter it is
# installed into rather than whichever python3 is on PATH.
PY=${PYTHON:-$(cd "$KIT/.." && pwd)/.venv/bin/python3}; [ -x "$PY" ] || PY=python3
step() { echo; echo "== $1"; }
run()  { "$@" || FAIL=1; }
pipeline() { run "$PY" "$KIT/pipeline_check.py" "$@"; }
cd "$W"

step "crawl edge cases";              "$PY" "$KIT/make_edge_cases.py" cases >/dev/null; run "$PY" "$KIT/check_crawl.py" "$CRAWL" cases
"$PY" "$KIT/make_chain.py" c1 --orphan --duplicate --out-of-order >/dev/null
"$PY" "$KIT/make_chain.py" c2 --orphan --duplicate --shuffle --midnight >/dev/null

step "pipeline: orphan + duplicate + out-of-order"
pipeline --crawl "$CRAWL" c1
step "pipeline: shuffled blocks + block at midnight, machine clock Europe/Bucharest"
TZ=Europe/Bucharest pipeline --crawl "$CRAWL" c2
step "pipeline: crash during the 2nd database, then resume"
pipeline --crawl "$CRAWL" c2 --crash-after 2

step "pipeline: 10 new blocks appended to the newest file (incremental)"
"$PY" "$KIT/grow_chain.py" c2 10 >/dev/null
pipeline --crawl "$CRAWL" c2 --keep

step "pipeline: undo data that arrives after the next file was started"
"$PY" "$KIT/make_chain.py" c3 --orphan --shuffle --late-undo 8 >/dev/null
pipeline --crawl "$CRAWL" c3 --awaiting 8
"$PY" "$KIT/grow_chain.py" c3 10 >/dev/null
pipeline --crawl "$CRAWL" c3 --keep

step "thermal guard"
run "$PY" "$KIT/guard_check.py"

step "main-chain hash dump against a fake node"
"$PY" "$KIT/fake_node.py" c1 --port 18444 >/dev/null & NODE=$!; sleep 1
if "$PY" -m datagen.node_main_chain --url http://127.0.0.1:18444 \
     --cookie c1/fake_datadir/.cookie --out c1/node_hashes.txt -q \
   && "$PY" -c "
import sys; sys.path.insert(0, '$KIT')
import blockgen as bg
from datagen import node_main_chain
got = node_main_chain.load('c1/node_hashes.txt')
sys.exit(0 if got == bg.expected_results('c1/blocks', 0)['main_chain'] else 1)"; then
  echo "OK   dumped hashes match the expected main chain ($(wc -l < c1/node_hashes.txt) heights)"
else
  echo "FAIL dumped hashes do not match the expected main chain"; FAIL=1
fi
kill $NODE 2>/dev/null

step "tx-size counts rebuilt from the .dat files, bypassing the databases"
mkdir -p "$W/rebuilt"
if DATAGEN_BLOCKS_DIR=$(pwd)/c1/blocks DATAGEN_DATABASE_DIR="$W/rebuilt" \
     "$PY" -m datagen.tx_size_from_files --crawl "$CRAWL" \
       --hashes c1/node_hashes.txt --out "$W/rebuilt/from_files.json" -q \
   && "$PY" -c "
import sys; sys.path.insert(0, '$KIT')
import blockgen as bg
from datagen import daily_tx_size
got = daily_tx_size.load_buckets('$W/rebuilt/from_files.json')
sys.exit(0 if got == bg.expected_results('c1/blocks', 0)['sizes'] else 1)"; then
  echo "OK   rebuilt counts match expected (no database involved)"
else
  echo "FAIL rebuilt counts do not match expected"; FAIL=1
fi

step "one UTC day recomputed from a fake node, with no file and no database"
DAY=2013-03-16
"$PY" "$KIT/fake_node.py" c1 --port 18443 >/dev/null & NODE=$!; sleep 1
if "$PY" -c "
import sys; sys.path.insert(0, '$KIT')
import blockgen as bg
from datagen import node_day, node_rpc
with node_rpc.Node('http://127.0.0.1:18443', cookie='c1/fake_datadir/.cookie') as node:
    got = node_day.verify('$DAY', node=node, verbose=False)
exp = bg.expected_results('c1/blocks', 0)
sys.exit(0 if got.satoshi == exp['amounts_satoshi']['$DAY']
            and got.counts == exp['sizes']['$DAY']
            and [got.fees, got.median_rate] == exp['fees']['$DAY']
            and [got.created, got.spent] == exp['coins']['$DAY'] else 1)"; then
  echo "OK   day total, bands, fees and coins match expected"
else
  echo "FAIL day total, bands, fees or coins do not match expected"; FAIL=1
fi
kill $NODE 2>/dev/null
echo; [ $FAIL = 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"; rm -rf "$W"; exit $FAIL
