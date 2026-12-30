"""camtest.py - camera check, PC only (the board is not used).
Measures what the camera really delivers and whether x265 keeps up in real time.
Usage: py camtest.py ["camera name"]"""
import os, re, subprocess, sys, time
FF = os.environ.get("FFMPEG", "ffmpeg")

def run(args, t):
    p = subprocess.run([FF, "-hide_banner", "-nostdin"] + args, capture_output=True, timeout=t + 40)
    return p.stderr.decode(errors="replace")

def cams():
    o = run(["-list_devices", "true", "-f", "dshow", "-i", "dummy"], 10)
    return re.findall(r'"([^"]+)" \(video\)', o)

def last_stats(o):
    ls = [l for l in re.split(r"[\r\n]+", o) if l.startswith("frame=")]
    return ls[-1] if ls else "(no stats: " + o.strip()[-200:].replace("\n", " | ") + ")"

def info(o):
    return [l.strip() for l in o.split("\n") if "Stream #" in l and "Video" in l]

if len(sys.argv) > 1: cam = sys.argv[1]
else:
    c = cams(); print("cameras:", c)
    if not c: sys.exit("no camera found")
    cam = c[0]
print("using:", cam)
modes = {"default": [], "mjpeg 640x480 30": ["-vcodec", "mjpeg", "-video_size", "640x480", "-framerate", "30"]}
for name, opt in modes.items():
    print("\n=== mode:", name)
    o = run(["-f", "dshow"] + opt + ["-i", "video=" + cam, "-t", "8", "-fps_mode", "passthrough", "-f", "null", "-"], 8)
    for l in info(o): print("  input:", l)
    ls = last_stats(o); print("  capture 8 s:", ls)
    m = re.search(r"frame=\s*(\d+)", ls)
    if m: print("  => camera really delivers about %.1f frames/s" % (int(m.group(1)) / 8.0))
    o = run(["-f", "dshow", "-rtbufsize", "64M"] + opt + ["-i", "video=" + cam, "-t", "12",
        "-vf", "fps=15,scale=480:270", "-c:v", "libx265", "-preset", "veryfast", "-b:v", "250000",
        "-x265-params", "keyint=30:vbv-maxrate=250:vbv-bufsize=125:repeat-headers=1:log-level=error", "-f", "null", "-"], 12)
    print("  encode 12 s:", last_stats(o))
print("\ndone")
