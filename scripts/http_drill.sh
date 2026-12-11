#!/usr/bin/env bash
# Real HTTP walkthrough for Flowquilt: boots the stdlib HTTP server against a
# fresh reel, drives the seal -> import -> withdraw -> deliver chain with curl,
# verifies the rejected single-trace chart leaves no receipt, and restarts the
# server to prove persistence/replay.
#
#   bash scripts/http_drill.sh [WORK_DIR] [PORT]
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${1:-/tmp/flowquilt-http}"
PORT="${2:-23012}"
FX="$ROOT/fixtures"
DOCS="$WORK/docs"
REEL="$WORK/reel"
LOG="$WORK/http-server.log"
BASE="http://127.0.0.1:$PORT"
PY="${PYTHON:-python3}"
export PYTHONPATH="$ROOT/src"
export PYTHONDONTWRITEBYTECODE=1

rm -rf "$WORK"
mkdir -p "$DOCS"
"$PY" -I "$ROOT/scripts/prep_docs.py" "$FX" "$DOCS" >/dev/null

SERVER_PID=""
cleanup() { [ -n "$SERVER_PID" ] && kill "$SERVER_PID" 2>/dev/null || true; }
trap cleanup EXIT

wait_healthy() {
  curl -sS --retry 40 --retry-connrefused --retry-delay 1 "$BASE/healthz" >/dev/null \
    || { echo "server did not become healthy"; cat "$LOG"; exit 1; }
}

echo "+ starting HTTP server on $BASE (reel=$REEL)"
"$PY" -m flowquilt --reel "$REEL" serve --port "$PORT" --host 127.0.0.1 >"$LOG" 2>&1 &
SERVER_PID=$!
wait_healthy
echo "server healthy (pid $SERVER_PID)"

# api TAG METHOD PATH [BODY_FILE]
api() {
  local tag="$1" method="$2" path="$3" body="${4:-}"
  local out="$WORK/$tag.json" status_file="$WORK/$tag.status"
  echo "+ $method $path${body:+ body=@$body} (tag=$tag)"
  if [ -n "$body" ]; then
    curl -sS -o "$out" -w '%{http_code}' -X "$method" \
      -H 'Content-Type: application/json' --data-binary "@$body" "$BASE$path" \
      >"$status_file"
  else
    curl -sS -o "$out" -w '%{http_code}' -X "$method" "$BASE$path" >"$status_file"
  fi
  echo "  HTTP $(cat "$status_file")  body: $(head -c 500 "$out")"
}

echo; echo "== routes catalog =="
api routes GET /routes
jq -r '.POST[]' "$WORK/routes.json" | grep -E 'declare|spool|seal|attach|withdraw|deliver' | sed 's/^/  POST /'
jq -r '.GET[]' "$WORK/routes.json" | grep -E '/api/(flow|receipt|receipt-check|outfeed-ledger|pages|compare)' | sed 's/^/  GET  /'

echo; echo "== declare + spool + seal drift and quiet over HTTP =="
api declare-drift POST /api/declare "$DOCS/drift-roster.json"
api spool-drift-0 POST /api/spool "$DOCS/drift-bundle-bin-0.json"
api spool-drift-8 POST /api/spool "$DOCS/drift-bundle-bin-8.json"
api seal-drift POST /api/seal "$DOCS/seal-drift.json"
jq -c . "$WORK/seal-drift.json"
api declare-quiet POST /api/declare "$DOCS/quiet-roster.json"
api spool-quiet-0 POST /api/spool "$DOCS/quiet-bundle-bin-0.json"
api spool-quiet-8 POST /api/spool "$DOCS/quiet-bundle-bin-8.json"
api seal-quiet POST /api/seal "$DOCS/seal-quiet.json"
jq -c . "$WORK/seal-quiet.json"

echo; echo "== diagnosis over HTTP =="
api flow-drift GET '/api/flow?window=drift'
jq '{decision, tail: .tail.exact, observed: .observed.absolute_net_flow}' "$WORK/flow-drift.json"
api flow-quiet GET '/api/flow?window=quiet'
jq '{decision, tail: .tail.exact, observed: .observed.absolute_net_flow}' "$WORK/flow-quiet.json"
api compare GET '/api/compare?first=drift&second=quiet'
jq '{equal_occupancy, equal_crossings, decisions}' "$WORK/compare.json"

echo; echo "== install the compliant imported chart artifact =="
api attach-remote POST /api/attach "$FX/remote-chart.json"
jq '{window, route, digest}' "$WORK/attach-remote.json"

echo; echo "== one narrow member exits =="
api withdraw-one POST /api/withdraw "$FX/withdraw-one.json"
jq '{notice, members}' "$WORK/withdraw-one.json"

echo; echo "== single-trace narrow chart over HTTP: expect 409 chart-minimum =="
api deliver-narrow-reject POST /api/deliver "$DOCS/req-narrow-after-one.json"
echo "status=$(cat "$WORK/deliver-narrow-reject.status")"
jq -c . "$WORK/deliver-narrow-reject.json"

echo; echo "== rejected request must have no receipt (expect 404) =="
api receipt-narrow-missing GET '/api/receipt?window=drift&request=narrow-after-one'
echo "status=$(cat "$WORK/receipt-narrow-missing.status")"
jq -c . "$WORK/receipt-narrow-missing.json"

echo; echo "== multi-trace alpha chart still delivered over HTTP =="
api deliver-alpha POST /api/deliver "$DOCS/req-alpha-multi.json"
echo "status=$(cat "$WORK/deliver-alpha.status")"
jq '{request, route, traces: .contents.traces, cost, receipt}' "$WORK/deliver-alpha.json"

echo; echo "== vault attempt under chart authorization: expect 409 release-route =="
api deliver-vault-blocked POST /api/deliver "$DOCS/req-drift-vault-full.json"
echo "status=$(cat "$WORK/deliver-vault-blocked.status")"
jq -c . "$WORK/deliver-vault-blocked.json"

echo; echo "== receipt recheck and ledger over HTTP =="
api receipt-check GET '/api/receipt-check?window=drift&request=alpha-multi'
jq '.' "$WORK/receipt-check.json"
api ledger GET '/api/outfeed-ledger?window=drift'
jq '.' "$WORK/ledger.json"

echo; echo "== restart the HTTP server against the same reel and replay =="
kill "$SERVER_PID" 2>/dev/null || true
wait "$SERVER_PID" 2>/dev/null || true
"$PY" -m flowquilt --reel "$REEL" serve --port "$PORT" --host 127.0.0.1 >"$LOG" 2>&1 &
SERVER_PID=$!
wait_healthy
echo "server restarted (pid $SERVER_PID)"
api receipt-after-restart GET '/api/receipt?window=drift&request=alpha-multi'
if cmp -s "$WORK/receipt-after-restart.json" "$WORK/deliver-alpha.json"; then
  echo "ASSERT OK: HTTP replay after server restart is byte-identical to the delivered receipt"
else
  echo "ASSERT FAIL: restart replay differs"
  diff "$WORK/deliver-alpha.json" "$WORK/receipt-after-restart.json" || true
fi
api pages-chart GET '/api/pages?window=drift&route=chart&limit=10'
jq '{counts, requests: [.records[] | {group, request, route}]}' "$WORK/pages-chart.json"

# Explicit status assertions for the contract of the HTTP chain.
FAIL=0
check_status() {
  local tag="$1" expected="$2"
  local actual; actual="$(cat "$WORK/$tag.status")"
  if [ "$actual" = "$expected" ]; then
    echo "ASSERT OK: $tag HTTP $actual";
  else
    echo "ASSERT FAIL: $tag HTTP $actual != $expected"; FAIL=1
  fi
}
check_status deliver-narrow-reject 409
check_status receipt-narrow-missing 404
check_status deliver-alpha 200
check_status deliver-vault-blocked 409
check_status receipt-after-restart 200
echo "HTTP drill complete; artifacts in $WORK"
exit "$FAIL"
