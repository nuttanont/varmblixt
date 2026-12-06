#!/usr/bin/env python3
"""Smooth rainbow for the VARMBLIXT lamp, driven from the Mac with Matter MoveToColor (xy).

Why not the lamp's built-in ColorLoop: its firmware glitches when hue wraps
358°→0° (a white flash between red and orange), and the hue→xy mapping dwells
at the pure red/green/blue corners. Here the Mac sends evenly spaced xy points
and the lamp fades between them, so there is no hue wrap and no dwelling.

    python3 xyloop.py                    # 20 s per rainbow, forever (Ctrl+C stops)
    python3 xyloop.py --period 40        # slower
    python3 xyloop.py --steps 48         # more points per cycle
    python3 xyloop.py --duration 120     # stop after 2 minutes
"""

import argparse
import colorsys
import json
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SHELL_JS = os.path.join(HERE, "node_modules/@matter/nodejs-shell/dist/esm/app.js")
OPTS = {"optionsMask": {}, "optionsOverride": {}}


def srgb_to_xy(r, g, b):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = lin(r), lin(g), lin(b)
    X = 0.4124 * r + 0.3576 * g + 0.1805 * b
    Y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    Z = 0.0193 * r + 0.1192 * g + 0.9505 * b
    s = X + Y + Z
    return X / s, Y / s


def rainbow(steps):
    """Fully saturated sRGB hue wheel as xy points, all inside the lamp's gamut."""
    pts = []
    for i in range(steps):
        x, y = srgb_to_xy(*colorsys.hsv_to_rgb(i / steps, 1.0, 1.0))
        pts.append((min(65279, round(x * 65536)), min(65279, round(y * 65536))))
    return pts


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--node", default="1")
    p.add_argument("--endpoint", default="1")
    p.add_argument("--period", type=float, default=20.0, help="seconds per full rainbow (default 20)")
    p.add_argument("--steps", type=int, default=36, help="xy points per rainbow (default 36)")
    p.add_argument("--duration", type=float, default=0, help="seconds to run, 0 = forever")
    p.add_argument("--log", help="write matter.js shell output to this file")
    a = p.parse_args()
    if a.steps < 1 or a.period <= 0:
        p.error("--steps must be >= 1 and --period > 0")

    step = a.period / a.steps
    if step < 0.3:
        sys.exit("Too fast: keep period/steps >= 0.3 s so each command lands in time.")
    tt = max(1, round(step * 10))  # transitionTime is in tenths of a second
    pts = rainbow(a.steps)
    tgt = f"{a.node} {a.endpoint}"

    out = open(a.log, "w") if a.log else subprocess.DEVNULL
    proc = subprocess.Popen(["node", SHELL_JS], stdin=subprocess.PIPE, stdout=out,
                            stderr=subprocess.STDOUT, text=True, cwd=HERE)

    def send(cmd):
        proc.stdin.write(cmd + "\n")
        proc.stdin.flush()

    def color_loop_off():
        send("commands colorcontrol colorloopset '" + json.dumps({
            "updateFlags": {"updateAction": True}, "action": 0, "direction": 1,
            "time": 30, "startHue": 0, **OPTS}) + f"' {tgt}")

    try:
        time.sleep(4)
        send(f"nodes connect {a.node}")
        time.sleep(6)
        color_loop_off()  # the built-in loop would fight our commands
        time.sleep(1)
        send(f"commands onoff on {tgt}")
        time.sleep(1)
        print(f"Rainbow: {a.period}s per cycle, {a.steps} points, fade {tt / 10}s each. Ctrl+C to stop.")
        start = time.monotonic()
        i = 0
        while a.duration == 0 or time.monotonic() - start < a.duration:
            x, y = pts[i % a.steps]
            send("commands colorcontrol movetocolor '" + json.dumps(
                {"colorX": x, "colorY": y, "transitionTime": tt, **OPTS}) + f"' {tgt}")
            i += 1
            # Schedule against the start time so small delays don't accumulate.
            time.sleep(max(0.0, start + i * step - time.monotonic()))
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        # A second Ctrl+C must not abort cleanup and orphan the shell (it holds ~/.matter/shell-0).
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        try:
            send("exit")
            proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        if out is not subprocess.DEVNULL:
            out.close()


if __name__ == "__main__":
    main()
