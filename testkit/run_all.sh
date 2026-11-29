#!/usr/bin/env bash
# Run the whole test kit.  Usage: run_all.sh PATH/TO/crawl PATH/TO/query.py [PATH/TO/verify_day.py]
set -u
CRAWL=$(realpath "$1"); MODULE=$(realpath "$2"); VERIFY=${3:+$(realpath "$3")}
KIT=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d); FAIL=0
step() { echo; echo "== $1"; }
run()  { "$@" || FAIL=1; }
cd "$W"
step "crawl edge cases";              python3 "$KIT/make_edge_cases.py" cases >/dev/null; run python3 "$KIT/check_crawl.py" "$CRAWL" cases
step "pipeline: orphan + duplicate + out-of-order"
python3 "$KIT/make_chain.py" c1 --orphan --duplicate --out-of-order >/dev/null; run python3 "$KIT/pipeline_check.py" --module "$MODULE" --crawl "$CRAWL" c1
step "pipeline: shuffled blocks + block at midnight, machine clock Europe/Bucharest"
python3 "$KIT/make_chain.py" c2 --orphan --duplicate --shuffle --midnight >/dev/null; TZ=Europe/Bucharest run python3 "$KIT/pipeline_check.py" --module "$MODULE" --crawl "$CRAWL" c2
step "pipeline: crash during the 2nd database, then resume"
run python3 "$KIT/pipeline_check.py" --module "$MODULE" --crawl "$CRAWL" c2 --crash-after 2
step "pipeline: 10 new blocks appended to the newest file (incremental)"
python3 "$KIT/grow_chain.py" c2 10 >/dev/null; run python3 "$KIT/pipeline_check.py" --module "$MODULE" --crawl "$CRAWL" c2 --keep
step "thermal guard";                  run python3 "$KIT/guard_check.py" --module "$MODULE"
if [ -n "${VERIFY}" ]; then
  step "verify_day.py against a fake node"
  python3 "$KIT/fake_node.py" c1 --port 18443 >/dev/null & NODE=$!; sleep 1
  OUT=$(python3 "$VERIFY" 2013-03-16 --datadir c1/fake_datadir --port 18443)
  EXP=$(python3 -c "import sys; sys.path.insert(0,'$KIT'); import blockgen as bg; e=bg.expected_results('c1/blocks', 0); print(e['amounts_satoshi'].get('2013-03-16', 0))")
  GOT=$(echo "$OUT" | sed -n 's/^total outputs: \([0-9.]*\) BTC/\1/p')
  if python3 -c "import sys; from decimal import Decimal as D; sys.exit(0 if D('$GOT')*100000000 == D('$EXP') else 1)"; then echo "OK   verify_day total matches ($GOT BTC)"; else echo "FAIL verify_day: got $GOT, expected $EXP sat"; FAIL=1; fi
  kill $NODE 2>/dev/null
fi
echo; [ $FAIL = 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"; rm -rf "$W"; exit $FAIL
