# AI Guidelines for This Repository

> **Purpose:** This document guides AI assistants (and new developers) in working safely, consistently, and effectively in this production codebase. Read this before making any changes.

---

## 1. Project Overview

**What this system does:**
This is a lightweight energy consumption tracker that hooks into Claude Code's `UserPromptSubmit` event. Every time a developer submits a prompt, the tool measures the local machine's power draw, estimates CO₂ emissions, and logs the result to a CSV file for later review.

**Who uses it:**
Individual developers running Claude Code locally. The tool is installed per-project — each project that wants energy tracking must register the hook in its own `.claude/settings.json`.

**What problem it solves:**
It gives developers visibility into the environmental footprint of AI-assisted coding sessions — energy per prompt, CO₂ per session, and trends over time. It makes the invisible cost of AI usage tangible and observable.

---

## 2. Architectural Overview

**High-level architecture:**
Single-user, local-only tool. No server, no database, no network (unless the optional CodeCarbon API key is configured). Two Python scripts, one CSV log file.

```
Claude Code (host)
    │
    └─ UserPromptSubmit hook
           │
           ▼
    track_energy.py          ← measurement script (hook entry point)
           │
           ├─ CodeCarbon (primary)   or   Fallback estimator (secondary)
           │
           └─ ~/.claude_energy_tracker/energy_log.csv   ← append-only log
                      │
                      ▼
           energy_cli.py            ← CLI viewer for reviewing logs
```

**Key components:**

| Component | File | Responsibility |
|-----------|------|----------------|
| Hook script | `track_energy.py` | Measure energy per prompt, write CSV row, return hook decision |
| CLI viewer | `energy_cli.py` | Read, filter, aggregate, and display energy log |
| CSV log | `~/.claude_energy_tracker/energy_log.csv` | Append-only persistent store |
| Hook config | `.claude/settings.json` (per project) | Registers hook with Claude Code for that project only |

**Data flow summary:**
1. User submits a prompt in Claude Code.
2. Claude Code fires `UserPromptSubmit`, executing `track_energy.py` via stdin/stdout JSON.
3. The script measures energy (CodeCarbon or fallback), appends a CSV row, then returns `{"decision": "approve", ...}` to Claude Code.
4. Developer later runs `energy_cli.py` to review logs.

---

## 3. Tech Stack & Tooling

| Category | Choice |
|----------|--------|
| Language | Python 3 (no version pin — assumed 3.8+) |
| Energy measurement | `codecarbon >= 2.4.0` |
| Data persistence | CSV (stdlib `csv` module) |
| CLI I/O | stdlib only (`sys`, `os`, `json`, `datetime`, `pathlib`, `time`) |
| Terminal output | ANSI color codes (no third-party library) |
| Infrastructure | None — runs entirely on the developer's local machine |
| Build tooling | None — no build step, no packaging |
| Testing framework | None present *(see Section 7)* |

**No external services are required.** The optional `CODECARBON_CO2_SIGNAL_API_KEY` env var improves carbon intensity accuracy but is never mandatory.

---

## 4. Code Organization

```
claude-code-energy-tracker/
├── track_energy.py        # Hook source file — DO NOT slow this down
├── energy_cli.py          # CLI viewer — safe to extend
├── settings.json          # Installation template (copy to target project's .claude/)
├── requirements.txt       # Single dependency: codecarbon>=2.4.0
├── README.md              # User-facing documentation
├── .gitignore             # Excludes .venv, .idea
└── .claude/
    ├── settings.local.json    # Live hook config for this repo (dogfooding)
    └── hooks/
        └── track_energy.py    # Deployed hook — copy of track_energy.py
```

**Ownership boundaries:**
- `track_energy.py` / `.claude/hooks/track_energy.py` is on the critical path of every Claude Code prompt. Changes here affect all users immediately.
- `energy_cli.py` is read-only by design (does not write to the CSV). It is safe to extend with new display features.
- `settings.json` is the installation template — it is not active itself. The live hook config for this repo is `.claude/settings.local.json`.

**How to add new modules safely:**
- New measurement logic belongs in `track_energy.py` behind the existing try/except fallback pattern.
- New CLI commands belong in `energy_cli.py` as new `argparse` subcommands.
- Do NOT introduce new files unless absolutely necessary — the minimal surface area is intentional.
- Do NOT add a database, web server, or external API dependency without explicit discussion.

---

## 5. Development Rules

### AI MUST do:
- Read `track_energy.py` and `energy_cli.py` fully before suggesting any changes.
- Preserve the existing fallback pattern: if CodeCarbon fails, estimation must still work.
- Maintain the existing CSV schema exactly. Adding columns is a breaking change for existing users (see Section 6).
- Keep `track_energy.py` fast. The hook runs synchronously on every prompt submission. Any added latency directly degrades developer experience.
- Ensure `stdout` from `track_energy.py` contains **only** the JSON decision object. Any other output (print statements, debug logs) will corrupt the hook protocol.
- Use `stderr` for any diagnostic output in `track_energy.py`.

### AI MUST NOT do:
- Add `print()` statements to `track_energy.py` that write to `stdout` — this breaks the hook JSON protocol.
- Change the CSV column order or rename existing headers without a migration plan.
- Add blocking network calls to `track_energy.py` (the hook must return quickly).
- Remove the fallback estimator — some users may not have CodeCarbon installed or it may fail.
- Modify `settings.json` hook registration without understanding how Claude Code processes hook configs.
- Use `tracker._prepare_emissions_data()` replacement without verifying the new CodeCarbon API is equivalent — this is a protected method access and may break on CodeCarbon upgrades.
- Add features that write user prompt content to any remote system.

### AI should ALWAYS check before changes:
- Does this change affect `stdout` output from `track_energy.py`?
- Does this change add latency to the hook execution path?
- Does this change alter the CSV schema in any way?
- Is CodeCarbon's API being used correctly (protected method access is fragile)?
- Will this work when CodeCarbon is NOT installed?

---

## 6. Production Safety Rules

### Critical areas — do not touch casually:
1. **CSV schema** (`CSV_HEADERS` in `track_energy.py`): Existing log files will break if columns are added, removed, or reordered without migration logic.
2. **Hook stdout protocol**: `track_energy.py` must output exactly one JSON object to stdout. Nothing else.
3. **Hook execution time**: The 0.3s sleep is the minimum measurement window for CodeCarbon. Do not increase it without strong justification.
4. **Fallback estimator constants**: The 15W baseline and 475 gCO₂/kWh world-average are deliberate conservative estimates. Do not change them without evidence.

### Backward compatibility rules:
- The CSV log file at `~/.claude_energy_tracker/energy_log.csv` is user data. Never delete, truncate, or schema-break it without explicit user confirmation and migration tooling.
- The `--clear` command in `energy_cli.py` already requires confirmation — preserve this safeguard.

### Migration & rollout constraints:
- This tool is installed per-project. Tracking is only active in projects that have explicitly added `.claude/settings.json` with the hook config — it does NOT run globally.
- Any change to the CSV schema requires a migration function that handles existing files with the old schema (or clear documentation that the old log file must be manually deleted).
- Changes to `.claude/settings.json` require the user to reload/restart Claude Code in that project for the hook change to take effect.

---

## 7. Testing Strategy

**Current state:** No automated tests exist in this repository.

**What must be covered if tests are added:**
- `track_energy.py`: Test that stdout output is always valid JSON with `decision` key, even when CodeCarbon raises an exception.
- `track_energy.py`: Test the fallback estimator produces non-zero, non-negative energy values.
- `energy_cli.py`: Test CSV parsing handles missing files, empty files, and files with extra/missing columns gracefully.
- CSV schema: Test that `append_row` writes exactly the columns in `CSV_HEADERS` order.

**What is intentionally not tested:**
- CodeCarbon's internal measurement accuracy (third-party library responsibility).
- Actual hardware power readings (environment-dependent, not mockable meaningfully).
- Claude Code hook integration (requires running Claude Code itself).

**Assumption:** The codebase prioritizes simplicity over test coverage. If you add tests, use Python's stdlib `unittest` or `pytest` — do not introduce heavy test frameworks.

---

## 8. Error Handling & Observability

### Logging rules:
- `track_energy.py`: All diagnostic output goes to `stderr`. `stdout` is reserved for the hook JSON protocol exclusively.
- `energy_cli.py`: User-facing errors go to `stdout` (it's interactive). Use `sys.exit(1)` for fatal errors.
- Neither script uses Python's `logging` module — plain `print(..., file=sys.stderr)` is the convention.

### Error handling patterns:
```python
# Pattern: try CodeCarbon, fall back silently
try:
    # ... CodeCarbon measurement
except Exception:
    # ... fallback estimation
```
- Errors are swallowed in the hook to prevent blocking the user's prompt. This is intentional.
- The fallback values are logged to CSV so the row is never empty.

### Metrics & alerting:
- No metrics infrastructure exists. The CSV log IS the observability layer.
- There is no alerting. This is expected for a local developer tool.

### What to observe if something seems wrong:
- Check `~/.claude_energy_tracker/energy_log.csv` for rows with fallback values (cpu_power_w ≈ 9.0, ram_power_w ≈ 3.0, gpu_power_w = 0.0 — the fallback sets GPU to zero explicitly, not estimated).
- Check that hook output is valid JSON by running `track_energy.py` manually with a test payload on stdin.

---

## 9. Security & Data Handling

### Auth / AuthZ:
- No authentication. The tool is single-user, local-only.
- The CSV file is readable by anyone with access to the user's home directory. This is acceptable for a local dev tool.

### Secrets handling:
- The only optional secret is `CODECARBON_CO2_SIGNAL_API_KEY` (environment variable).
- This key is never written to disk by this tool.
- Do NOT add any mechanism that writes API keys, tokens, or credentials to the CSV log or any other file.

### PII and sensitive data rules:
- **Prompt previews are stored in the CSV.** Only the first 120 characters are saved, with newlines stripped.
- This means partial user prompts (which may contain sensitive content) exist in `~/.claude_energy_tracker/energy_log.csv`.
- Do NOT increase the preview length without informing users of the privacy implication.
- Do NOT send prompt content to any remote service.
- The `--clear` command exists specifically to let users delete their log.

### Hook security:
- The hook runs arbitrary Python code on the developer's machine. This is a standard Claude Code hook risk, not specific to this tool.
- The tool does not escalate privileges, modify system files, or communicate with external systems (unless the optional API key is set for CodeCarbon's carbon grid intensity lookup).

---

## 10. Performance & Scalability

### Known constraints:
- The hook adds ~300ms latency to every prompt submission (the `time.sleep(0.3)` measurement window).
- This is a deliberate trade-off: shorter = less accurate CodeCarbon measurement, longer = more annoying to users.
- The CSV file grows unboundedly. After thousands of prompts, reads will slow down slightly. No cleanup is automated.

### Performance rules:
- Do NOT add any operation to `track_energy.py` that could block indefinitely (network calls, file locks, subprocess spawns).
- Keep memory usage minimal — the hook is a short-lived subprocess, not a long-running service.
- `energy_cli.py` reads the entire CSV into memory. This is acceptable for the expected scale (thousands of rows). Do NOT do this for millions of rows without adding streaming/pagination.

### Load assumptions:
- Single user, single machine.
- Expected volume: tens to hundreds of prompts per day.
- No concurrency concerns — hook is always a single subprocess per prompt.

---

## 11. How AI Should Propose Changes

### How to suggest refactors:
- Always scope proposals to the minimum change needed. This is a small, focused tool — it should stay that way.
- Frame suggestions as: "Here is what changes, here is what it affects, here is the risk."
- Never propose adding a database, API layer, or background service without explicit user request.

### How to validate impact:
1. Confirm `track_energy.py` still outputs valid JSON to stdout after the change.
2. Confirm the CSV schema is unchanged (or provide migration logic).
3. Confirm CodeCarbon failure still triggers the fallback path.
4. Manually test the hook by running: `echo '{"prompt": "test", "session_id": "abc"}' | python3 track_energy.py`

### How to communicate risk:
- Explicitly call out any change that touches: stdout output, CSV schema, hook latency, or the fallback estimator.
- Use this label for high-risk changes: `⚠️ PRODUCTION RISK:` followed by a one-line explanation.
- Propose rollback steps for any change that modifies the CSV schema.

### Example safe change:
> Adding a new `--format` flag to `energy_cli.py` that changes display formatting. No CSV changes, no hook changes. Low risk.

### Example high-risk change:
> Adding a new column to `CSV_HEADERS` in `track_energy.py`. This breaks all existing log files. Requires: migration script, user documentation, version bump.

---

## 12. Known Gaps & Future Improvements

### Confirmed gaps (inferred from code):
- **No automated tests.** The entire codebase is untested. Any change carries regression risk.
- **No Python version pin.** `requirements.txt` only specifies `codecarbon>=2.4.0`. If CodeCarbon drops Python 3.8 support, this could silently break.
- **Protected method access.** `tracker._prepare_emissions_data()` is a non-public CodeCarbon API. A CodeCarbon update could rename or remove it without notice.
- **Token estimation is a rough heuristic.** `len(prompt) / 4` does not account for Unicode, special tokens, or model-specific tokenization. Results are approximate.
- **No log rotation.** The CSV grows indefinitely. Users with long-running usage will accumulate large files.
- **No schema versioning.** If the CSV schema changes, there is no mechanism to detect or migrate old files.

### Risk areas to monitor:
- CodeCarbon API changes (especially `_prepare_emissions_data` and `EmissionsTracker` constructor).
- Claude Code hook protocol changes (stdin/stdout JSON format, hook event names).
- Changes to `settings.json` hook config structure if Claude Code updates its config format.

### Intentional simplifications (not bugs):
- No database — CSV is deliberate for simplicity and portability.
- No web UI — CLI-only is deliberate.
- Live dashboard (`--stats`, `--visualize`) polls the CSV file every 3 seconds — no background process or file watcher is used, which is intentional for simplicity.

---

*This document was generated during onboarding analysis on 2026-03-15. Update it when the architecture, schema, or core conventions change.*