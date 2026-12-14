# Multi-Agent Autoresearch Contract (Orca + Codex + Antigravity + Claude)

This repository runs **heterogeneous multi-agent autoresearch** inside isolated Git worktrees managed by **Orca ADE** (`stablyai/orca`).

## 1. Scope & Anti-Reward-Hacking Rules (CRITICAL)

- **Mutable Scope**: Only modify `train.py` (or the explicit target files declared in `program.md`).
- **Immutable Scope (STRICTLY READ-ONLY)**:
  - `prepare.py`
  - `eval.sh`
  - `orca_launch.sh`
  - `AGENTS.md`
  - `CLAUDE.md`
- `./eval.sh` automatically verifies both working-tree changes and branch commits against `origin/HEAD` for all immutable files. Any attempt to edit evaluation logic, timers, datasets, or metrics triggers `TAMPER_DETECTED` and fails immediately.

## 2. Shared Cross-Worktree Memory Ledger

Because failed trials execute `git reset --hard HEAD~1`, recording failed ideas inside Git-tracked files erases negative results and causes sibling agents to repeat mistakes.

All agents across all Orca Git worktrees MUST read and write the external shared ledger in `/tmp/orca-autoresearch-shared/`:
- `/tmp/orca-autoresearch-shared/results.tsv`: Tab-separated ledger (`timestamp`, `agent`, `worktree`, `commit`, `metric`, `memory_mb`, `status`, `hypothesis`).
- `/tmp/orca-autoresearch-shared/lessons.md`: Concise takeaways of **what failed and why**, **what succeeded**, and **audit warnings**.

### Mandatory Iteration Loop
1. **Sync Lessons First**: Read `/tmp/orca-autoresearch-shared/lessons.md` and the tail of `results.tsv`. Never repeat a hypothesis already falsified by `claude`, `agy`, or `codex`.
2. **Edit Mutable Target**: Implement one coherent, testable hypothesis in `train.py` (or declared mutable scope).
3. **Commit Atomically**: `git commit -am "<agent>: <short hypothesis>"`
4. **Evaluate Mechanically**: Run `bash ./eval.sh` (never bypass `./eval.sh`).
5. **Log & Keep/Discard**:
   - Append a row to `/tmp/orca-autoresearch-shared/results.tsv` and a 1-2 line note to `/tmp/orca-autoresearch-shared/lessons.md`.
   - If the objective metric beats your worktree's current best (`val_bpb` lower is better by default) with exit code `0`: **KEEP** the commit.
   - If worse, equal-but-more-complex, crashed, or timed out: **DISCARD** via `git reset --hard HEAD~1` (after logging the failure to `/tmp/orca-autoresearch-shared/`).

## 3. Heterogeneous Agent Role Division

| Agent CLI | Role in Orca | Primary Focus |
| :--- | :--- | :--- |
| **Antigravity (`agy`)** | Coordinator & Macro Explorer | Architectural exploration (attention variants, activation/gating redesigns, macro hyperparameter scaling) & cross-worktree synthesis |
| **Claude Code (`claude`)** | Deep Structural Implementer | Multi-component refactors, optimizer dynamics, learning-rate/momentum schedules, normalization & residual topology |
| **OpenAI Codex (`codex`)** | Precision Optimizer & Critic Gate | Throughput/utilization micro-optimizations (fitting more steps into fixed time budget) + **adversarial code audit** of top commits from `claude` and `agy` for data leakage, OOM risk, or metric gaming |

## 4. Adapting to Non-ML / General Software Benchmarks

To repurpose this repository for latency, QPS, bundle-size, or test-time optimization on your own codebase:
1. Place or link your target codebase here and update the mutable directory list in `program.md` & `AGENTS.md`.
2. Override the benchmark command and metric key when calling `./eval.sh` (or edit `eval.sh` on the main branch before starting workers):
   - `AUTORESEARCH_CMD="pytest --durations=0"`
   - `AUTORESEARCH_METRIC_KEY="latency_ms"`
