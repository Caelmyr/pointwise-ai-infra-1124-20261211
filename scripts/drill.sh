#!/usr/bin/env bash
# Flowquilt triage drill: real CLI operations against the bundled drift/quiet
# fixtures.  Every command below invokes `python3 -m flowquilt` in a fresh
# --reel account; each CLI process is a separate process, so the "reopen and
# replay" steps are genuine restarts.
#
#   bash scripts/drill.sh [WORK_DIR]
#
# Default work dir: /tmp/flowquilt-drill.  The whole work tree is regenerated.
# A full transcript is written to $WORK/transcript.log.
set -u

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WORK="${1:-/tmp/flowquilt-drill}"
FX="$ROOT/fixtures"
DOCS="$WORK/docs"
OUT="$WORK/out"
PY="${PYTHON:-python3}"
export PYTHONPATH="$ROOT/src"
export PYTHONDONTWRITEBYTECODE=1

rm -rf "$WORK"
mkdir -p "$DOCS" "$OUT"
exec > >(tee "$WORK/transcript.log") 2>&1

PASS=0
FAIL=0

hr() { printf '\n======================================================================\n%s\n======================================================================\n' "$*"; }
say() { printf '\n--- %s ---\n' "$*"; }

# Run a CLI command; always succeed the harness; record rc and outputs.
cli() {
  local tag="$1"; shift
  echo "+ flowquilt $*"
  "$PY" -m flowquilt "$@" >"$OUT/$tag.out" 2>"$OUT/$tag.err"
  local rc=$?
  echo "exit=$rc"
  if [ -s "$OUT/$tag.out" ]; then echo "[stdout]"; cat "$OUT/$tag.out"; fi
  if [ -s "$OUT/$tag.err" ]; then echo "[stderr]"; cat "$OUT/$tag.err"; fi
  return 0
}

# Run a CLI command expected to fail with a given code; assert rc!=0 and code.
cli_reject() {
  local tag="$1" expected_code="$2"; shift 2
  echo "+ flowquilt $*"
  "$PY" -m flowquilt "$@" >"$OUT/$tag.out" 2>"$OUT/$tag.err"
  local rc=$?
  echo "exit=$rc (expected non-zero, code ~ $expected_code)"
  echo "[stderr]"; cat "$OUT/$tag.err"
  if [ "$rc" -eq 0 ]; then
    echo "ASSERT FAIL: $tag succeeded but rejection was expected"; FAIL=$((FAIL+1))
  elif grep -q "\"code\":\"$expected_code\"" "$OUT/$tag.err"; then
    echo "ASSERT OK: rejected with code $expected_code"; PASS=$((PASS+1))
  else
    echo "ASSERT FAIL: $tag did not report code $expected_code"; FAIL=$((FAIL+1))
  fi
}

jqget() { jq -r "$1" "$2"; }

hr "Flowquilt drift/quiet triage drill"
echo "ROOT=$ROOT"; echo "WORK=$WORK"; echo "python=$($PY --version 2>&1)"

say "Stage 0: extract fixture envelopes into CLI documents"
"$PY" -I "$ROOT/scripts/prep_docs.py" "$FX" "$DOCS"

load_window() {
  local acct="$1" name="$2"
  cli "declare-$name" --reel "$acct" declare "@$DOCS/$name-roster.json"
  for bundle in "$DOCS"/$name-bundle-*.json; do
    local bid; bid="$(basename "$bundle" .json)"
    cli "spool-$name-$bid" --reel "$acct" spool "@$bundle"
  done
  cli "seal-$name" --reel "$acct" seal '{"window":"'"$name"'"}'
}

hr "Stage 1: two windows in one ledger - identical marginals, different verdict"
CMP="$WORK/compare"
load_window "$CMP" drift
load_window "$CMP" quiet

say "Exact directional reflection diagnosis for drift"
cli flow-drift --reel "$CMP" flow drift
jq '{decision: .decision, observed: .observed, tail: .tail, threshold: .threshold, units: [.units[] | {trace, net, orientation}]}' "$OUT/flow-drift.out"

say "Exact directional reflection diagnosis for quiet"
cli flow-quiet --reel "$CMP" flow quiet
jq '{decision: .decision, observed: .observed, tail: .tail, threshold: .threshold, units: [.units[] | {trace, net, orientation}]}' "$OUT/flow-quiet.out"

say "Legacy marginal comparison (occupancy + undirected crossings equal)"
cli compare-drift-quiet --reel "$CMP" compare drift quiet
jq '{equal_occupancy: .equal_occupancy, equal_crossings: .equal_crossings, decisions: .decisions}' "$OUT/compare-drift-quiet.out"

say "Program-decided outlet policy"
cli outlets-drift --reel "$CMP" outlets drift
jq '{window, diagnosis, default_policy, policy_route, route}' "$OUT/outlets-drift.out"
cli outlets-quiet --reel "$CMP" outlets quiet
jq '{window, diagnosis, default_policy, policy_route, route}' "$OUT/outlets-quiet.out"

say "Issue along the original seal -> issue chain (policy chooses route)"
cli issue-drift --reel "$CMP" issue '{"window":"drift"}'
jq '{window, route, digest}' "$OUT/issue-drift.out"
cli issue-quiet --reel "$CMP" issue '{"window":"quiet"}'
jq '{window, route, digest}' "$OUT/issue-quiet.out"

hr "Stage 2: alarm window default outlet = isolated vault; both outlets tried"
VAULT="$WORK/vault"
load_window "$VAULT" drift
cli issue-vault --reel "$VAULT" issue '{"window":"drift"}'
jq '{route, digest}' "$OUT/issue-vault.out"

say "Actually deliver per-request clips to the isolated library (vault)"
cli deliver-vault-full --reel "$VAULT" deliver "@$DOCS/req-drift-vault-full.json"
jq '{request, route, receipt, cost, clip_count: (.contents.clips|length), first_clip: .contents.clips[0]}' "$OUT/deliver-vault-full.out"

say "Attempt the chart outlet under the vault authorization (must be refused)"
cli_reject deliver-chart-blocked release-route --reel "$VAULT" deliver "@$DOCS/req-drift-chart-blocked.json"

say "Vault ledger index and pages (only the vault delivery exists)"
cli ledger-vault --reel "$VAULT" outfeed-ledger drift
jq '.' "$OUT/ledger-vault.out"
cli pages-vault --reel "$VAULT" pages drift --route vault --limit 5
jq '{counts, records: [.records[] | {request, route, receipt}]}' "$OUT/pages-vault.out"

hr "Stage 3: compliant cross-cabinet import + narrow single-trace rejection (CLI)"
NARROW="$WORK/narrow"
load_window "$NARROW" drift
cli attach-remote --reel "$NARROW" attach "@$FX/remote-chart.json"
jq '{window, route, digest}' "$OUT/attach-remote.out"
cli withdraw-one-narrow --reel "$NARROW" withdraw "@$FX/withdraw-one.json"
jq '{notice, members}' "$OUT/withdraw-one-narrow.out"

say "narrow has only t01 left; the single-trace chart must be rejected"
cli_reject narrow-one chart-minimum --reel "$NARROW" deliver "@$DOCS/req-narrow-after-one.json"
say "No receipt may exist for the rejection"
cli_reject receipt-narrow-missing not-found --reel "$NARROW" receipt drift narrow-after-one
cli ledger-narrow-empty --reel "$NARROW" outfeed-ledger drift
jq '.' "$OUT/ledger-narrow-empty.out"

say "A suitable multi-trace chart (alpha, 7 still-eligible) still delivers"
cli deliver-alpha-multi --reel "$NARROW" deliver "@$DOCS/req-alpha-multi.json"
jq '{request, route, receipt, traces: .contents.traces, cost}' "$OUT/deliver-alpha-multi.out"

hr "Stage 4: rerun in two independent ledgers with the same imported chart artifact"
run_contract() {
  local variant="$1" withdrawal="$2"
  local acct="$WORK/contract-$variant"
  load_window "$acct" drift
  cli "attach-$variant" --reel "$acct" attach "@$FX/remote-chart.json" >/dev/null
  cli "alpha-$variant" --reel "$acct" deliver "@$DOCS/req-alpha-1.json"
  cp "$OUT/alpha-$variant.out" "$acct-alpha-receipt.json"
  jq '{request, route, traces: .contents.traces, cost, receipt}' "$OUT/alpha-$variant.out"
  cli "beta-$variant" --reel "$acct" deliver "@$DOCS/req-beta-1.json"
  jq '{request, route, traces: .contents.traces, cost, receipt}' "$OUT/beta-$variant.out"

  say "[$variant] apply $withdrawal"
  cli "withdraw-$variant" --reel "$acct" withdraw "@$FX/$withdrawal"
  jq '{notice, members}' "$OUT/withdraw-$variant.out"

  say "[$variant] prepare and send gamma"
  if [ "$variant" = one ]; then
    # withdraw-one leaves t01 as the sole member of the {alpha,beta,gamma}
    # participation bucket -> the protection contract must reject gamma.
    cli_reject "gamma-$variant" chart-contract --reel "$acct" deliver "@$DOCS/req-gamma-1.json"
  else
    # withdraw-pair removes both t00 and t01: every non-empty bucket has >=2
    # traces, so gamma is really delivered with six contributors.
    cli "gamma-$variant" --reel "$acct" deliver "@$DOCS/req-gamma-1.json"
    jq '{request, route, traces: .contents.traces, cost, receipt}' "$OUT/gamma-$variant.out"
    cp "$OUT/gamma-$variant.out" "$acct-gamma-receipt.json"
  fi

  say "[$variant] reopen (fresh CLI process) and replay original alpha request"
  cli "replay-alpha-$variant" --reel "$acct" receipt drift alpha-1
  if cmp -s "$OUT/replay-alpha-$variant.out" "$acct-alpha-receipt.json"; then
    echo "ASSERT OK: reopened receipt for alpha-1 is byte-identical to the original delivery receipt"; PASS=$((PASS+1))
  else
    echo "ASSERT FAIL: alpha-1 replay differs"; FAIL=$((FAIL+1)); diff "$acct-alpha-receipt.json" "$OUT/replay-alpha-$variant.out" || true
  fi
  cli "replay-deliver-alpha-$variant" --reel "$acct" deliver "@$DOCS/req-alpha-1.json"
  if cmp -s "$OUT/replay-deliver-alpha-$variant.out" "$acct-alpha-receipt.json"; then
    echo "ASSERT OK: re-delivering alpha-1 is idempotent and returns the same receipt"; PASS=$((PASS+1))
  else
    echo "ASSERT FAIL: idempotent alpha-1 delivery differs"; FAIL=$((FAIL+1))
  fi
  cli "check-alpha-$variant" --reel "$acct" receipt-check drift alpha-1
  jq '.' "$OUT/check-alpha-$variant.out"
  cli "ledger-$variant" --reel "$acct" outfeed-ledger drift
  jq '{delivered, groups}' "$OUT/ledger-$variant.out"
  cli "pages-$variant" --reel "$acct" pages drift --limit 10
  jq '{counts, requests: [.records[] | {group, request, route}]}' "$OUT/pages-$variant.out"
}

# one variant: cli_reject already records the chart-contract assertion.
run_contract one withdraw-one.json
run_contract pair withdraw-pair.json

say "Cross-ledger comparison: can each account write the new gamma chart?"
echo "contract-one gamma stderr:"; cat "$OUT/gamma-one.err"
echo "contract-one ledger:"; jq -c '{delivered, groups:[.groups[]|{group,chart}]}' "$OUT/ledger-one.out"
echo "contract-pair gamma receipt summary:"; jq -c '{traces:.contents.traces,cost:.cost,receipt:.receipt}' "$OUT/gamma-pair.out"
echo "contract-pair ledger:"; jq -c '{delivered, groups:[.groups[]|{group,chart}]}' "$OUT/ledger-pair.out"

hr "Stage 5: preserve the normal shift (demo actually delivers a chart)"
cli demo-regular --reel "$WORK/regular" demo
jq '{ticket_route: .ticket.route, receipt_request: .receipt.request, traces: .receipt.contents.traces, cost: .receipt.cost, decision: .report.decision}' "$OUT/demo-regular.out"

hr "Drill summary"
echo "assertions passed: $PASS"
echo "assertions failed: $FAIL"
echo "transcript: $WORK/transcript.log"
echo "accounts:   $WORK/{compare,vault,narrow,contract-one,contract-pair,regular}"
[ "$FAIL" -eq 0 ]
