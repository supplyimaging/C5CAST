#!/usr/bin/env python3
"""pitest.py - can this computer encode the C5CAST video in real time?  (no board or camera needed)
Runs the same x265 settings as the panel on a test picture for each symbol rate and reports the speed.
speed 1.0x or more = fine; below 1.0x the picture will stutter: set C5PRESET=superfast (or ultrafast) before starting the panel.
Usage: python3 pitest.py [preset]"""
import os, re, subprocess, sys
FF = os.environ.get("FFMPEG", "ffmpeg"); preset = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("C5PRESET", "veryfast")
for sr, (w, h, fps) in ((125, (320, 180, 10)), (250, (480, 270, 15)), (333, (640, 360, 25))):
    ts = int(sr * 1000 * 48128 / 33282 * (0.8 if sr >= 333 else 1.0)); vid = int(ts * 0.82) - 16000
    cmd = [FF, "-hide_banner", "-nostdin", "-f", "lavfi", "-i", f"testsrc2=size={w}x{h}:rate={fps}", "-t", "20", "-c:v", "libx265",
           "-preset", preset, "-b:v", str(vid), "-x265-params", f"keyint={fps*2}:vbv-maxrate={vid//1000}:vbv-bufsize={vid//2000}:log-level=error",
           "-f", "null", "-"]
    o = subprocess.run(cmd, capture_output=True).stderr.decode(errors="replace")
    m = re.findall(r"speed=\s*([\d.]+)x", o)
    print(f"{sr} kS  {w}x{h} {fps} fps  preset {preset}:  speed {m[-1] + 'x' if m else '?  ' + o[-200:]}")
