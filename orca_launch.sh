#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# One-Click Multi-Agent Orca Dispatcher (Claude Code + Antigravity/agy + Codex)
# ==============================================================================

SHARED_DIR="${AUTORESEARCH_SHARED_DIR:-/tmp/orca-autoresearch-shared}"
ITERATIONS="${AUTORESEARCH_ITERATIONS:-8}"
ORCA_BIN="${ORCA_CLI_COMMAND:-orca}"

mkdir -p "$SHARED_DIR"
[ -f "$SHARED_DIR/results.tsv" ] || printf "timestamp\tagent\tworktree\tcommit\tmetric\tpeak_vram_mb\tstatus\tsummary\n" > "$SHARED_DIR/results.tsv"
[ -f "$SHARED_DIR/lessons.md" ] || printf "# Cross-Worktree Autoresearch Shared Lessons\n\n" > "$SHARED_DIR/lessons.md"

cat > "$SHARED_DIR/spec_claude.md" <<EOF
Read and obey AGENTS.md, CLAUDE.md, and program.md.
Role: Claude Code Deep Structural Implementer.
Run ${ITERATIONS} autonomous autoresearch iterations optimizing the primary metric via 'bash ./eval.sh'.
Focus area: optimizer dynamics (Muon/AdamW tuning), learning rate & momentum schedules, normalization, and residual stream architecture.
Before every iteration, read ${SHARED_DIR}/lessons.md and ${SHARED_DIR}/results.tsv to avoid duplicating sibling worktrees.
Log every kept or reverted trial to ${SHARED_DIR}/results.tsv and ${SHARED_DIR}/lessons.md.
EOF

cat > "$SHARED_DIR/spec_agy.md" <<EOF
Read and obey AGENTS.md and program.md.
Role: Google Antigravity (agy) Macro Architectural Explorer.
Run ${ITERATIONS} autonomous autoresearch iterations optimizing the primary metric via 'bash ./eval.sh'.
Focus area: attention mechanisms, positional/rotary embeddings, MLP gating/activations, and depth-vs-width parameter efficiency.
Before every iteration, read ${SHARED_DIR}/lessons.md and ${SHARED_DIR}/results.tsv to build on cross-worktree insights.
Log every kept or reverted trial to ${SHARED_DIR}/results.tsv and ${SHARED_DIR}/lessons.md.
EOF

cat > "$SHARED_DIR/spec_codex.md" <<EOF
Read and obey AGENTS.md and program.md.
Role: OpenAI Codex Precision Optimizer & Adversarial Critic Gate.
1. Run $((ITERATIONS > 2 ? ITERATIONS - 2 : ITERATIONS)) autonomous autoresearch iterations optimizing step throughput, memory footprint, and compile efficiency via 'bash ./eval.sh'.
2. Audit top KEEP commits logged in ${SHARED_DIR}/results.tsv from sibling 'claude' and 'agy' worktrees for metric gaming, data leakage, numerical instability, or hidden regressions, and write audit verdicts to ${SHARED_DIR}/lessons.md.
EOF

echo "[orca_launch] Shared ledger & worker specs prepared at: $SHARED_DIR"

if [[ "${1:-}" == "--dry-run" ]]; then
  echo "[orca_launch] Dry run complete. Inspect specs in $SHARED_DIR/spec_*.md"
  exit 0
fi

if command -v "$ORCA_BIN" >/dev/null 2>&1 && "$ORCA_BIN" status --json >/dev/null 2>&1; then
  echo "[orca_launch] Orca runtime active! Spawning 3 isolated worktree workers..."
  "$ORCA_BIN" orchestration worker-start --agent claude --spec-file "$SHARED_DIR/spec_claude.md"
  "$ORCA_BIN" orchestration worker-start --agent antigravity --spec-file "$SHARED_DIR/spec_agy.md"
  "$ORCA_BIN" orchestration worker-start --agent codex --spec-file "$SHARED_DIR/spec_codex.md"
  echo "[orca_launch] Dispatched Claude + Antigravity (agy) + Codex workers!"
  echo "[orca_launch] Monitor shared results with: column -t -s \$'\\t' $SHARED_DIR/results.tsv"
else
  echo "[orca_launch] Orca runtime not detected on CLI."
  echo "Next steps:"
  echo "  1. Open Orca ADE (https://orca.dev) and open this repository."
  echo "  2. Enable Settings -> Experimental -> Orchestration."
  echo "  3. Re-run './orca_launch.sh' inside an Orca terminal (or invoke '/orchestration' in Orca chat)."
fi
