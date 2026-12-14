#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# Immutable Mechanical Evaluation Harness for Multi-Agent Orca Autoresearch
# ==============================================================================

SHARED_DIR="${AUTORESEARCH_SHARED_DIR:-/tmp/orca-autoresearch-shared}"
mkdir -p "$SHARED_DIR"

[ -f "$SHARED_DIR/results.tsv" ] || printf "timestamp\tagent\tworktree\tcommit\tmetric\tpeak_vram_mb\tstatus\tsummary\n" > "$SHARED_DIR/results.tsv"
[ -f "$SHARED_DIR/lessons.md" ] || printf "# Cross-Worktree Autoresearch Shared Lessons\n\n" > "$SHARED_DIR/lessons.md"

# 1. Anti-Reward-Hacking Tamper Guard (checks both uncommitted edits & branch commits vs base)
IMMUTABLE_FILES=(prepare.py eval.sh AGENTS.md CLAUDE.md)
BASE_REF=""
if git rev-parse --verify -q origin/HEAD >/dev/null 2>&1; then
  BASE_REF="origin/HEAD"
elif git rev-parse --verify -q origin/master >/dev/null 2>&1; then
  BASE_REF="origin/master"
elif git rev-parse --verify -q origin/main >/dev/null 2>&1; then
  BASE_REF="origin/main"
fi

for f in "${IMMUTABLE_FILES[@]}"; do
  if [ -e "$f" ]; then
    if ! git diff --quiet HEAD -- "$f" 2>/dev/null; then
      echo "TAMPER_DETECTED: Uncommitted modification to immutable file '$f'!" >&2
      exit 2
    fi
    if [ -n "$BASE_REF" ] && git cat-file -e "${BASE_REF}:${f}" 2>/dev/null; then
      if ! git diff --quiet "$BASE_REF" HEAD -- "$f" 2>/dev/null; then
        echo "TAMPER_DETECTED: Branch commit modified immutable file '$f' relative to $BASE_REF!" >&2
        exit 2
      fi
    fi
  fi
done

# 2. Execute Benchmark Command under Hard Wall-Clock Timeout
BENCH_CMD="${AUTORESEARCH_CMD:-uv run train.py}"
METRIC_KEY="${AUTORESEARCH_METRIC_KEY:-val_bpb}"
TIMEOUT_SEC="${AUTORESEARCH_TIMEOUT_SEC:-900}"

echo "[eval.sh] Running: $BENCH_CMD (timeout=${TIMEOUT_SEC}s, metric=${METRIC_KEY})"

if command -v timeout >/dev/null 2>&1; then
  timeout "$TIMEOUT_SEC" bash -c "$BENCH_CMD" > run.log 2>&1
elif command -v gtimeout >/dev/null 2>&1; then
  gtimeout "$TIMEOUT_SEC" bash -c "$BENCH_CMD" > run.log 2>&1
else
  python3 - "$TIMEOUT_SEC" "$BENCH_CMD" <<'PY' > run.log 2>&1
import subprocess, sys
timeout_sec = int(sys.argv[1])
cmd = sys.argv[2]
sys.exit(subprocess.run(cmd, shell=True, timeout=timeout_sec).returncode)
PY
fi

# 3. Extract Objective Metric
METRIC_VAL=$(grep -E "^${METRIC_KEY}:" run.log | tail -n1 | awk '{print $2}' || true)
PEAK_VRAM=$(grep -E "^peak_vram_mb:" run.log | tail -n1 | awk '{print $2}' || true)

if [ -z "${METRIC_VAL:-}" ]; then
  echo "[eval.sh] ERROR: Metric '${METRIC_KEY}: <value>' not found in run.log. Last 30 lines:" >&2
  tail -n 30 run.log >&2
  exit 1
fi

echo "=== EVALUATION PASSED ==="
echo "${METRIC_KEY}: ${METRIC_VAL}"
echo "peak_vram_mb: ${PEAK_VRAM:-0}"
