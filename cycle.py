#!/usr/bin/env python3
"""Rainbow color cycling for an IKEA VARMBLIXT lamp in Apple Home.

macOS command-line tools can't talk to HomeKit directly, so this script
drives a set of Shortcuts, one per hue step, through the `shortcuts` CLI.
Create them first (see README.md): "Varm Hue 00" ... "Varm Hue 11".

Usage:
    python3 cycle.py                 # loop forever, 4 s per step
    python3 cycle.py --step 2        # faster
    python3 cycle.py --rounds 3      # stop after 3 full rainbows
    python3 cycle.py --check         # only verify the shortcuts exist
"""

import argparse
import subprocess
import sys
import time

PREFIX = "Varm Hue"
STEPS = 12  # 30° per step: 0,30,60,...,330


def names(prefix, steps):
    return [f"{prefix} {i:02d}" for i in range(steps)]


def existing_shortcuts():
    out = subprocess.run(["shortcuts", "list"], capture_output=True, text=True, check=True)
    return set(line.strip() for line in out.stdout.splitlines())


def run_shortcut(name):
    # Shortcuts can stall when Home is slow to answer; don't let one step hang the loop.
    try:
        r = subprocess.run(["shortcuts", "run", name], capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        print(f"  ! {name}: timed out", file=sys.stderr)
        return
    if r.returncode != 0:
        print(f"  ! {name}: {r.stderr.strip() or 'failed'}", file=sys.stderr)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--prefix", default=PREFIX, help=f'shortcut name prefix (default "{PREFIX}")')
    p.add_argument("--steps", type=int, default=STEPS, help=f"number of hue shortcuts (default {STEPS})")
    p.add_argument("--step", type=float, default=4.0, help="seconds per color step (default 4)")
    p.add_argument("--rounds", type=int, default=0, help="full rainbows to run, 0 = forever")
    p.add_argument("--check", action="store_true", help="only check that the shortcuts exist")
    a = p.parse_args()

    if a.steps < 1:
        p.error("--steps must be >= 1")
    wanted = names(a.prefix, a.steps)
    have = existing_shortcuts()
    missing = [n for n in wanted if n not in have]
    if missing:
        print("Missing shortcuts:\n  " + "\n  ".join(missing), file=sys.stderr)
        print("Create them in the Shortcuts app first (see README.md).", file=sys.stderr)
        sys.exit(1)
    if a.check:
        print(f"All {a.steps} shortcuts found.")
        return

    print(f"Cycling {a.steps} hues, {a.step}s per step. Ctrl+C to stop.")
    rnd = 0
    try:
        while a.rounds == 0 or rnd < a.rounds:
            for i, name in enumerate(wanted):
                started = time.monotonic()
                print(f"  hue {i * 360 // a.steps:3d}°  ({name})")
                run_shortcut(name)
                # Keep a steady pace: subtract the time the shortcut itself took.
                time.sleep(max(0.0, a.step - (time.monotonic() - started)))
            rnd += 1
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
