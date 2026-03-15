#!/usr/bin/env python3
"""
energy-cli — View & analyse your Claude Code energy log.

Usage:
  energy-cli                  # show last 20 prompts
  energy-cli --all            # show every recorded prompt
  energy-cli --stats          # show aggregate stats
  energy-cli --top 5          # top 5 most expensive prompts
  energy-cli --session <id>   # filter by session id
  energy-cli --export json    # dump full log as JSON
  energy-cli --clear          # wipe the log (asks for confirmation)
"""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

# ── ANSI colours ─────────────────────────────────────────────────────────── #
RESET  = "\033[0m"
BOLD   = "\033[1m"
GREEN  = "\033[32m"
YELLOW = "\033[33m"
CYAN   = "\033[36m"
RED    = "\033[31m"
DIM    = "\033[2m"

LOG_FILE = Path.home() / ".claude_energy_tracker" / "energy_log.csv"

# ── Helpers ──────────────────────────────────────────────────────────────── #

def c(text, color):
    return f"{color}{text}{RESET}"


def load_rows() -> list[dict]:
    if not LOG_FILE.exists():
        return []
    with open(LOG_FILE, newline="") as f:
        return list(csv.DictReader(f))


def fmt_energy(kwh_str: str) -> str:
    kwh = float(kwh_str)
    if kwh >= 1e-3:
        return f"{kwh*1000:.4f} mWh"
    if kwh >= 1e-6:
        return f"{kwh*1e6:.4f} µWh"
    return f"{kwh*1e9:.4f} nWh"


def fmt_co2(kg_str: str) -> str:
    kg = float(kg_str)
    if kg >= 1e-3:
        return f"{kg*1000:.4f} mg"
    if kg >= 1e-6:
        return f"{kg*1e6:.4f} µg"
    return f"{kg*1e9:.4f} ng"


def fmt_duration(s_str: str) -> str:
    s = float(s_str)
    return f"{s:.2f}s"


def print_table(rows: list[dict]):
    if not rows:
        print(c("  No data found.", YELLOW))
        return

    # Header
    print()
    print(
        c(f"{'#':<4}", BOLD),
        c(f"{'Timestamp':<20}", BOLD),
        c(f"{'Energy':<14}", BOLD),
        c(f"{'CO₂':<14}", BOLD),
        c(f"{'Tokens':<8}", BOLD),
        c(f"{'Duration':<10}", BOLD),
        c("Prompt preview", BOLD),
    )
    print(c("─" * 100, DIM))

    for i, row in enumerate(rows, 1):
        ts      = row.get("timestamp", "")[:19]
        energy  = fmt_energy(row.get("energy_kwh", "0"))
        co2     = fmt_co2(row.get("co2_kg", "0"))
        tokens  = row.get("tokens_est", "?")
        dur     = fmt_duration(row.get("duration_s", "0"))
        preview = row.get("prompt_preview", "")[:45]

        print(
            c(f"{i:<4}", DIM),
            f"{ts:<20}",
            c(f"{energy:<14}", GREEN),
            c(f"{co2:<14}", YELLOW),
            f"{tokens:<8}",
            f"{dur:<10}",
            c(preview, CYAN),
        )
    print()


def print_stats(rows: list[dict]):
    if not rows:
        print(c("  No data to analyse.", YELLOW))
        return

    total_kwh   = sum(float(r.get("energy_kwh", 0)) for r in rows)
    total_co2   = sum(float(r.get("co2_kg", 0)) for r in rows)
    total_tok   = sum(int(r.get("tokens_est", 0)) for r in rows)
    total_dur   = sum(float(r.get("duration_s", 0)) for r in rows)
    n           = len(rows)

    avg_kwh     = total_kwh / n
    avg_co2     = total_co2 / n
    avg_tok     = total_tok / n

    sessions    = len({r.get("session_id") for r in rows})

    print()
    print(c("  ⚡  Energy Tracker — Aggregate Stats", BOLD))
    print(c("  " + "─" * 50, DIM))
    print(f"  {'Prompts tracked':<30} {c(str(n), CYAN)}")
    print(f"  {'Sessions':<30} {c(str(sessions), CYAN)}")
    print(f"  {'Total energy':<30} {c(fmt_energy(str(total_kwh)), GREEN)}")
    print(f"  {'Total CO₂':<30} {c(fmt_co2(str(total_co2)), YELLOW)}")
    print(f"  {'Total tokens (est.)':<30} {c(f'{total_tok:,}', CYAN)}")
    print(f"  {'Total tracked time':<30} {c(f'{total_dur:.2f}s', DIM)}")
    print(c("  " + "─" * 50, DIM))
    print(f"  {'Avg energy / prompt':<30} {c(fmt_energy(str(avg_kwh)), GREEN)}")
    print(f"  {'Avg CO₂ / prompt':<30} {c(fmt_co2(str(avg_co2)), YELLOW)}")
    print(f"  {'Avg tokens / prompt':<30} {c(f'{avg_tok:.0f}', CYAN)}")

    # Equivalent comparisons
    kwh_equiv_charge = total_kwh / 0.012  # fraction of a phone charge (12 Wh)
    print(c("  " + "─" * 50, DIM))
    print(f"  {'Phone charges equiv.':<30} {c(f'{kwh_equiv_charge:.5f}×', DIM)}")
    print(f"  {'Log file':<30} {c(str(LOG_FILE), DIM)}")
    print()


def top_prompts(rows: list[dict], n: int):
    sorted_rows = sorted(rows, key=lambda r: float(r.get("energy_kwh", 0)), reverse=True)
    print(c(f"\n  🔝  Top {n} most energy-intensive prompts\n", BOLD))
    print_table(sorted_rows[:n])


def draw_bar(value: float, max_val: float, width: int = 24) -> str:
    filled = int((value / max_val) * width) if max_val > 0 else 0
    return "█" * filled + "░" * (width - filled)


def plot_stats_inline(rows: list[dict]):
    """Render aggregate stats as icon bar charts."""
    if not rows:
        return

    n         = len(rows)
    total_kwh = sum(float(r.get("energy_kwh", 0)) for r in rows)
    total_co2 = sum(float(r.get("co2_kg",     0)) for r in rows)
    avg_kwh   = total_kwh / n
    avg_co2   = total_co2 / n

    print(c("\n  ⚡  Aggregate Visualization", BOLD))
    print(c("  " + "─" * 52, DIM))

    # Energy group — bars relative to total (total always = full bar)
    print(f"  {'Total Energy':<16}  {c(draw_bar(total_kwh, total_kwh), GREEN)}  {c(fmt_energy(str(total_kwh)), GREEN)}")
    print(f"  {'Avg / prompt':<16}  {c(draw_bar(avg_kwh,   total_kwh), GREEN)}  {c(fmt_energy(str(avg_kwh)),   GREEN)}")

    print(c("  " + "─" * 52, DIM))

    # CO₂ group — bars relative to total
    print(f"  {'Total CO₂':<16}  {c(draw_bar(total_co2, total_co2), YELLOW)}  {c(fmt_co2(str(total_co2)), YELLOW)}")
    print(f"  {'Avg / prompt':<16}  {c(draw_bar(avg_co2,   total_co2), YELLOW)}  {c(fmt_co2(str(avg_co2)),   YELLOW)}")

    print()


def live_loop(render_fn, interval: int = 3):
    """Refresh render_fn every `interval` seconds until Ctrl+C."""
    try:
        while True:
            os.system("clear")
            render_fn()
            print(c(f"  Refreshing every {interval}s · Ctrl+C to exit", DIM))
            time.sleep(interval)
    except KeyboardInterrupt:
        print()


# ── Entry point ───────────────────────────────────────────────────────────── #

def main():
    parser = argparse.ArgumentParser(
        description="View Claude Code per-prompt energy usage.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--all",        action="store_true", help="Show all rows")
    parser.add_argument("--stats",      action="store_true", help="Aggregate statistics")
    parser.add_argument("--top",        type=int, metavar="N", help="Top N costliest prompts")
    parser.add_argument("--session",    metavar="ID",          help="Filter by session ID")
    parser.add_argument("--export",     choices=["json", "csv"], help="Export format")
    parser.add_argument("--clear",      action="store_true",  help="Delete the log file")
    parser.add_argument("--visualize",  action="store_true",  help="Show stats + energy/CO₂ charts")
    parser.add_argument("--tail", "-n", type=int, default=20, metavar="N",
                        help="Number of recent rows to show (default: 20)")
    args = parser.parse_args()

    # ── Clear ──────────────────────────────────────────────────────────────── #
    if args.clear:
        confirm = input(c("  ⚠️  Delete all energy logs? [y/N] ", RED))
        if confirm.strip().lower() == "y":
            LOG_FILE.unlink(missing_ok=True)
            print(c("  Log cleared.", GREEN))
        else:
            print("  Aborted.")
        return

    rows = load_rows()

    if not rows:
        print(c("\n  No energy data yet.", YELLOW))
        print(f"  Make sure the hook is installed and you've run at least one prompt.\n")
        print(f"  Log path: {LOG_FILE}\n")
        return

    # ── Session filter ────────────────────────────────────────────────────── #
    if args.session:
        rows = [r for r in rows if args.session in r.get("session_id", "")]
        if not rows:
            print(c(f"\n  No rows for session '{args.session}'.\n", YELLOW))
            return

    # ── Export ────────────────────────────────────────────────────────────── #
    if args.export == "json":
        print(json.dumps(rows, indent=2))
        return
    if args.export == "csv":
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
        return

    # ── Visualize: live stats + inline bar chart ──────────────────────────── #
    if args.visualize:
        def render_visualize():
            r = load_rows()
            if args.session:
                r = [x for x in r if args.session in x.get("session_id", "")]
            print_stats(r)
            plot_stats_inline(r)
        live_loop(render_visualize)
        return

    # ── Stats: live aggregate stats ───────────────────────────────────────── #
    if args.stats:
        def render_stats():
            r = load_rows()
            if args.session:
                r = [x for x in r if args.session in x.get("session_id", "")]
            print_stats(r)
        live_loop(render_stats)
        return

    # ── Top N ─────────────────────────────────────────────────────────────── #
    if args.top:
        top_prompts(rows, args.top)
        return

    # ── Default: tail ─────────────────────────────────────────────────────── #
    display = rows if args.all else rows[-args.tail:]
    label   = "all" if args.all else f"last {args.tail}"
    print(c(f"\n  ⚡  Claude Code Energy Log — {label} prompts ({len(rows)} total)", BOLD))
    print_table(display)


if __name__ == "__main__":
    main()
