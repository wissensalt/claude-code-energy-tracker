# ⚡ Claude Code Energy Tracker

Track the energy consumption of every prompt you send during a Claude Code vibe-coding session,
using **CodeCarbon** and **Claude Code Hooks**.

![screenshot-visualize.png](screenshot-visualize.png)
---

## How it works

```
You type a prompt
       │
       ▼
UserPromptSubmit hook fires
       │
       ▼
track_energy.py runs
  ├── CodeCarbon measures CPU/RAM/GPU power draw
  ├── Estimates token count from prompt length
  └── Appends one row to ~/.claude_energy_tracker/energy_log.csv
       │
       ▼
Claude Code processes your prompt normally
```

---

## Installation

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Copy the `.claude` folder to your project

```bash
cp -r .claude /path/to/your/project/
```

The hook is registered **per project** — tracking is only active in projects that have the `.claude` folder.

### 3. Make the hook executable

```bash
chmod +x .claude/hooks/track_energy.py
```

### 4. Start Claude Code in your project

```bash
cd /path/to/your/project
claude
```

The hook will fire automatically on every prompt. You'll see a line like:

```
⚡ Energy tracked | 0.0021 µWh | CO₂: 0.0010 µg | ~47 tokens | source: codecarbon
```

---

## Viewing your energy log

```bash
# Last 20 prompts (default)
python3 energy_cli.py

# All prompts
python3 energy_cli.py --all

# Live aggregate stats — auto-refreshes every 3s (Ctrl+C to exit)
python3 energy_cli.py --stats

# Live stats + inline bar chart visualization — auto-refreshes every 3s
python3 energy_cli.py --visualize

# Top 5 most expensive prompts
python3 energy_cli.py --top 5

# Filter by session
python3 energy_cli.py --session <session_id>

# Export as JSON
python3 energy_cli.py --export json

# Clear the log
python3 energy_cli.py --clear
```

### Optional: install as a global CLI command

```bash
chmod +x energy_cli.py
sudo ln -s $(pwd)/energy_cli.py /usr/local/bin/energy-cli
# Then use anywhere:
energy-cli --stats
energy-cli --visualize
```

---

## Metrics tracked

| Column               | Description                                 |
|----------------------|---------------------------------------------|
| `timestamp`          | ISO timestamp when the prompt was submitted |
| `session_id`         | Claude Code session ID                      |
| `prompt_preview`     | First 120 characters of the prompt          |
| `duration_s`         | Seconds the hook measurement ran            |
| `energy_kwh`         | Energy consumed (kWh) — from CodeCarbon     |
| `co2_kg`             | Estimated CO₂ equivalent (kg)               |
| `cpu_power_w`        | Average CPU power draw (Watts)              |
| `ram_power_w`        | Average RAM power draw (Watts)              |
| `gpu_power_w`        | GPU power draw if detected (Watts)          |
| `tokens_est`         | Estimated token count (~4 chars/token)      |
| `energy_per_token_j` | Energy in Joules per estimated token        |

---

## Notes

- **CodeCarbon measures the hook process itself**, not the actual LLM inference on Anthropic's
  servers. It captures your local machine's energy footprint per prompt.
- For server-side inference energy, you'd need access to Anthropic's data center metrics (not
  publicly available).
- The fallback estimator (used if CodeCarbon isn't installed) assumes ~15 W average laptop draw.
- CodeCarbon uses your region's **carbon intensity** automatically — set
  `CODECARBON_CO2_SIGNAL_API_KEY` for more accurate data.

---

## File locations

| File                                      | Purpose                                    |
|-------------------------------------------|--------------------------------------------|
| `settings.json`                           | Installation template — copy to your project's `.claude/` |
| `.claude/settings.local.json`             | Live hook config for this repo (dogfooding)               |
| `.claude/hooks/track_energy.py`           | The measurement script                                    |
| `energy_cli.py`                           | CLI viewer                                                |
| `~/.claude_energy_tracker/energy_log.csv` | Your energy log (persists across sessions)                |
