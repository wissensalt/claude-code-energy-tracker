# CLAUDE.md — Claude Code Memory for This Repository

> For full context, read `AI_GUIDELINES.md`. This file is the fast-reference version.

## What This Repo Does

A per-project Claude Code hook that measures local machine energy usage on every prompt submission. Two scripts, one CSV log:

- `track_energy.py` — hook source file (deployed to `.claude/hooks/track_energy.py` in each target project)
- `energy_cli.py` — CLI viewer with live-refresh dashboard (`--stats`, `--visualize`) and one-shot commands
- `~/.claude_energy_tracker/energy_log.csv` — append-only user data, shared across all projects (never delete without confirmation)

**This repo dogfoods itself.** `.claude/settings.local.json` has the hook installed here too. `settings.json` at the root is the installation template users copy into their own projects.

## Critical Rules

### `track_energy.py` — Handle with care
- **stdout = hook JSON only.** Any extra `print()` to stdout breaks the Claude Code hook protocol silently.
- Use `stderr` for all diagnostics: `print("...", file=sys.stderr)`
- Must stay fast. The hook blocks prompt submission. Do not add blocking I/O or network calls.
- The `time.sleep(0.3)` is intentional — it's CodeCarbon's measurement window.
- Always preserve the `try/except` fallback. The tool must work even if CodeCarbon is not installed or crashes.

### CSV Schema — Never break silently
- Columns are defined in `CSV_HEADERS` in `track_energy.py`.
- Adding, removing, or reordering columns corrupts existing user log files.
- Any schema change requires a migration function + user docs.

### Hook scope
- The hook is registered **per project** in `.claude/settings.json`, not globally.
- The CSV log at `~/.claude_energy_tracker/energy_log.csv` is shared across all projects that have the hook.
- **Per-developer tracking is implicit.** The log lives in `~` (each developer's home directory), so one machine = one developer = one log. Do NOT add a `username` column — it is redundant and would be a breaking schema change.

## Before Any Change, Ask:
1. Does my change write anything to `stdout` in `track_energy.py`?
2. Does my change add latency to the hook path?
3. Does my change alter `CSV_HEADERS` in any way?
4. Does my change use `tracker._prepare_emissions_data()` differently? (protected method — fragile)
5. Does my change still work when CodeCarbon is not installed?

## Quick Test
```bash
# Run from the project where the hook is deployed:
echo '{"prompt": "test prompt", "session_id": "abc123"}' | python3 .claude/hooks/track_energy.py
```
Output must be a single valid JSON object with a `decision` key. Nothing else on stdout.

## Known Fragilities
- `tracker._prepare_emissions_data()` is a CodeCarbon private method — breaks on library upgrades
- No automated tests exist — every change carries regression risk
- Token estimation (`len(prompt) / 4`) is a rough heuristic, not accurate

## `energy_cli.py` — Key behaviors
- `--stats` and `--visualize` run a live loop (`live_loop`), refreshing every 3s until Ctrl+C. They reload the CSV on each cycle to pick up new rows written by the hook.
- `--visualize` shows `print_stats()` output + `plot_stats_inline()` — aggregate bars only, not per-row data.
- `plot_stats_inline()` uses Unicode block chars (`█░`) — no external library needed. Do not add a visualization dependency.
- All other commands (`--all`, `--top`, `--export`, etc.) are one-shot (no live loop).

## What NOT to Do
- Do not add `print()` to `track_energy.py` (use `stderr`)
- Do not add network calls to the hook path
- Do not remove the fallback estimator
- Do not increase prompt preview beyond 120 chars (PII risk)
- Do not send prompt content to any remote service
- Do not delete or truncate the CSV without user confirmation
- Do not add a third-party visualization library — inline bars use stdlib only
