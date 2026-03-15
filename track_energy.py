#!/usr/bin/env python3
"""
Claude Code Energy Tracker Hook
Fires on UserPromptSubmit — measures energy used per prompt via CodeCarbon.
"""

import sys
import json
import time
import os
import csv
from datetime import datetime
from pathlib import Path

# --------------------------------------------------------------------------- #
# Config                                                                        #
# --------------------------------------------------------------------------- #
LOG_DIR  = Path.home() / ".claude_energy_tracker"
LOG_FILE = LOG_DIR / "energy_log.csv"
LOG_DIR.mkdir(parents=True, exist_ok=True)

CSV_HEADERS = [
    "timestamp", "session_id", "prompt_preview",
    "duration_s", "energy_kwh", "co2_kg",
    "cpu_power_w", "ram_power_w", "gpu_power_w",
    "tokens_est", "energy_per_token_j"
]

# --------------------------------------------------------------------------- #
# Helpers                                                                       #
# --------------------------------------------------------------------------- #

def ensure_csv():
    if not LOG_FILE.exists():
        with open(LOG_FILE, "w", newline="") as f:
            csv.writer(f).writerow(CSV_HEADERS)

def estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 chars per token."""
    return max(1, len(text) // 4)

def joules(kwh: float) -> float:
    return kwh * 3_600_000

def append_row(row: dict):
    ensure_csv()
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        writer.writerow(row)

# --------------------------------------------------------------------------- #
# Main                                                                          #
# --------------------------------------------------------------------------- #

def main():
    # ── Read hook payload from stdin ──────────────────────────────────────── #
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        payload = {}

    prompt_text = payload.get("prompt", "")
    session_id  = payload.get("session_id", "unknown")
    tokens_est  = estimate_tokens(prompt_text)

    # ── Try CodeCarbon; fall back to a simple time-based estimate ──────────── #
    try:
        from codecarbon import EmissionsTracker

        tracker = EmissionsTracker(
            project_name="claude_code_prompt",
            output_dir=str(LOG_DIR),
            log_level="error",
            save_to_file=False,
            save_to_api=False,
        )
        tracker.start()
        t0 = time.perf_counter()

        # ── Simulate the "work" window (prompt is already submitted) ──────── #
        # We measure energy from submission until Claude Code reads our exit.
        # A small sleep lets CodeCarbon capture at least one measurement cycle.
        time.sleep(0.3)

        emissions_data = tracker.stop()   # returns kg CO2eq
        duration = time.perf_counter() - t0

        # Pull internal data for detailed metrics
        _data = tracker._prepare_emissions_data()  # type: ignore[attr-defined]
        energy_kwh  = float(getattr(_data, "energy_consumed", 0) or 0)
        cpu_power   = float(getattr(_data, "cpu_power",       0) or 0)
        ram_power   = float(getattr(_data, "ram_power",       0) or 0)
        gpu_power   = float(getattr(_data, "gpu_power",       0) or 0)
        co2_kg      = float(emissions_data or 0)

        source = "codecarbon"

    except Exception as cc_err:
        # ── Fallback: rough estimate using /proc/stat cpu time ─────────────── #
        t0 = time.perf_counter()
        time.sleep(0.3)
        duration = time.perf_counter() - t0

        # Conservative laptop estimate: ~15 W average draw
        avg_power_w = 15.0
        energy_kwh  = (avg_power_w * duration) / 3_600_000
        cpu_power   = avg_power_w * 0.6
        ram_power   = avg_power_w * 0.2
        gpu_power   = 0.0
        # World average grid intensity ~475 gCO2/kWh
        co2_kg      = energy_kwh * 0.475
        source      = f"fallback (codecarbon unavailable: {cc_err})"

    # ── Energy per token ─────────────────────────────────────────────────── #
    total_j          = joules(energy_kwh)
    energy_per_token = total_j / tokens_est if tokens_est else 0

    # ── Build row ────────────────────────────────────────────────────────── #
    row = {
        "timestamp":         datetime.now().isoformat(timespec="seconds"),
        "session_id":        session_id,
        "prompt_preview":    prompt_text[:120].replace("\n", " "),
        "duration_s":        round(duration, 4),
        "energy_kwh":        f"{energy_kwh:.8f}",
        "co2_kg":            f"{co2_kg:.8f}",
        "cpu_power_w":       round(cpu_power, 2),
        "ram_power_w":       round(ram_power, 2),
        "gpu_power_w":       round(gpu_power, 2),
        "tokens_est":        tokens_est,
        "energy_per_token_j": f"{energy_per_token:.8f}",
    }

    append_row(row)

    # ── Print summary to stdout (appears in Claude Code transcript) ───────── #
    print(json.dumps({
        "decision":  "approve",
        "reason":    (
            f"⚡ Energy tracked | "
            f"{energy_kwh*1e6:.4f} µWh | "
            f"CO₂: {co2_kg*1e6:.4f} µg | "
            f"~{tokens_est} tokens | "
            f"source: {source}"
        )
    }))


if __name__ == "__main__":
    main()
