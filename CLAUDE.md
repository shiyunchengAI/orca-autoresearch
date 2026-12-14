# Claude Code Instructions — Orca Multi-Agent Autoresearch

Read and strictly follow all rules in `@AGENTS.md` and `@program.md`.

## Autonomous Loop Discipline
1. **Never Pause Mid-Budget**: Once an autoresearch campaign starts, iterate continuously (`Read shared lessons -> Edit -> Commit -> bash ./eval.sh -> Log to /tmp/orca-autoresearch-shared/ -> Keep or git reset --hard HEAD~1`) until your assigned iteration budget completes or you are interrupted.
2. **Always Use `./eval.sh`**: Never call `uv run train.py` directly during official trials; `bash ./eval.sh` enforces immutable-file tamper checks and wall-clock timeouts.
3. **Preserve Negative Knowledge**: Write failed experiment takeaways to `/tmp/orca-autoresearch-shared/lessons.md` and `results.tsv` so sibling **Codex (`codex`)** and **Antigravity (`agy`)** worktrees immediately learn from them and do not re-test dead ends.
4. **Simplicity Bias**: If a change adds significant complexity for negligible metric gain (within noise), discard it and log why.
