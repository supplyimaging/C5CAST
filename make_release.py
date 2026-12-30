#!/usr/bin/env python3
"""make_release.py - build the one-folder download (and zip) of C5CAST for end users.

Run it AFTER make_install.py (which collects the firmware from your build):
    py make_release.py [version]
It writes release\\C5CAST\\ and release\\C5CAST-<version>.zip (Windows) and release\\C5CAST-pi-<version>.tar.gz (Raspberry Pi OS 64-bit), the Windows one containing:
    Start C5CAST.bat      double-click: installs what is missing, opens the control panel
    c5cast.py, frame.py   the control panel
    manifest.json + firmware\\*.bin   the firmware the panel's "Flash C5 board" button writes
    source\\              the firmware changes (GPL-3.0 requires the source to go with the binaries)
    README.txt, LICENSE.txt, LICENSE-NOTE.txt
GPL-3.0."""
import os, shutil, sys, zipfile
here = os.path.dirname(os.path.abspath(__file__))
ver = sys.argv[1] if len(sys.argv) > 1 else "0.4-test7"
inst = os.path.join(here, "install")
if not os.path.isfile(os.path.join(inst, "manifest.json")): sys.exit("run make_install.py first (install\\manifest.json is missing)")
out = os.path.join(here, "release"); top = os.path.join(out, "C5CAST")
shutil.rmtree(top, ignore_errors=True); os.makedirs(os.path.join(top, "source"))
def cp(a, b): shutil.copy2(os.path.join(here, a), os.path.join(top, b))
import glob
bats = sorted(glob.glob(os.path.join(here, "Start*C5CAST*.bat")) + glob.glob(os.path.join(here, "Start*.bat")))   # the browser may have renamed it
if not bats: sys.exit("the launcher 'Start C5CAST.bat' is not in this folder: save it next to make_release.py")
shutil.copy2(bats[0], os.path.join(top, "Start C5CAST.bat"))
for f in ("c5cast.py", "frame.py", "pitest.py", "touch.html", "c5cast.png", "c5cast.ico", "Add desktop icon.bat"):
    src = os.path.join("host", f) if os.path.isfile(os.path.join(here, "host", f)) else f      # works in the repo layout and in the flat layout
    cp(src, f)
shutil.copytree(os.path.join(inst, "firmware"), os.path.join(top, "firmware"))
cp(os.path.join("install", "manifest.json"), "manifest.json")
for f in ("usb_mode.c", "apply_patches.py", "english.py"):
    cp(os.path.join("firmware", "main", f) if f == "usb_mode.c" else os.path.join("patches", f), os.path.join("source", f))
open(os.path.join(top, "README.txt"), "w").write(f"""C5CAST {ver} - amateur-radio DATV transmitter on the Waveshare ESP32-C5-Zero (13 cm and 6 cm)

1. Double-click "Start C5CAST.bat". The first time it installs Python, ffmpeg and two Python packages if they are missing
   (it may ask you to run it again after installing Python or ffmpeg). Windows 10/11 only.
   To get a C5CAST icon on your desktop, double-click "Add desktop icon.bat" once.
2. Your browser opens the control panel. Plug in the C5 board, open "Flash the C5 board" and press "Flash C5 board".
   Tick the erase box for a first install. Wait for "Done".
3. Choose camera and microphone (or a test card), enter your callsign, set band, frequency and symbol rate, raise the level
   from 0, and press Start. Test into a dummy load first.

For licensed radio amateurs only. You are responsible for staying inside your licence and the band plan, for filtering the
output, and for identifying with your callsign.

Based on the ESP32-C5 DVB-S2 beacon by Photoluis / IZ7PDX (https://github.com/Photoluis/ESP32-C5_13-6CM_pdx-datv-beacon),
GPL-3.0. The firmware here is that project with a USB video input added; the changes are in source\\.
""")
cp("LICENSE", "LICENSE.txt")
open(os.path.join(top, "LICENSE-NOTE.txt"), "w").write("""This package contains GPL-3.0 licensed software and firmware. The complete corresponding source is in the
firmware folder of https://github.com/supplyimaging/C5CAST and the C5CAST changes are also in the source folder here.
It is based on https://github.com/Photoluis/ESP32-C5_13-6CM_pdx-datv-beacon by Luigi D'Arcangelo, IZ7PDX.
The panel (c5cast.py, frame.py) is GPL-3.0 too.
""")
z = os.path.join(out, f"C5CAST-{ver}.zip")
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
    for d, _, fs in os.walk(top):
        for f in fs:
            p = os.path.join(d, f); zf.write(p, os.path.join("C5CAST", os.path.relpath(p, top)))
print("folder:", top); print("zip:   ", z, f"({os.path.getsize(z)//1024} KiB)")

# ---- Raspberry Pi package (needs install-pi.sh and start-c5cast.sh, saved next to this script or in pi\\) ----
import tarfile
def find(n):
    for q in (os.path.join(here, "pi", n), os.path.join(here, n)):
        if os.path.isfile(q): return q
pis = {n: find(n) for n in ("install-pi.sh", "start-c5cast.sh")}
if not all(pis.values()):
    print("Pi package skipped: save install-pi.sh and start-c5cast.sh next to make_release.py")
else:
    pt = os.path.join(out, "C5CAST-pi"); shutil.rmtree(pt, ignore_errors=True)
    shutil.copytree(top, pt, ignore=shutil.ignore_patterns("Start C5CAST.bat", "Add desktop icon.bat", "c5cast.ico", "README.txt"))
    for n, q in pis.items():                      # shell scripts must have Unix line endings
        open(os.path.join(pt, n), "wb").write(open(q, "rb").read().replace(b"\r\n", b"\n"))
    open(os.path.join(pt, "README.txt"), "w").write(f"""C5CAST {ver} for Raspberry Pi 4/5 (Raspberry Pi OS 64-bit, desktop version)

1. Unpack this folder (for example in your home folder) and open a terminal in it.
2. Run:   bash install-pi.sh        (add --kiosk to open the panel full-screen on the touchscreen at every boot)
   It installs ffmpeg and the other packages. Then log out and in again, or reboot.
3. Start C5CAST from the menu or the desktop icon, or run:  ./start-c5cast.sh
   7-inch touchscreen: use the "C5CAST Touch" icon, or run:  ./start-c5cast.sh --kiosk   Tap the X to close it.
4. Plug in the C5 board and use "Flash C5 board" in the panel the first time. Choose the camera (USB webcam or the Pi camera
   module) and microphone, enter your callsign, raise the level from 0, and press Start. Test into a dummy load first.

Can this Pi encode the video in real time?   .venv/bin/python pitest.py   (speed 1.0x or more is fine)
If not, start with a lighter encoder setting:   C5PRESET=superfast ./start-c5cast.sh

Camera options (environment variables): C5CAMSIZE=640x360 (default), C5CAMFPS=30, C5CAMFMT=mjpeg (or none for raw cameras).

For licensed radio amateurs only. You are responsible for staying inside your licence and the band plan.
Based on the ESP32-C5 DVB-S2 beacon by Photoluis / IZ7PDX, GPL-3.0; the changes are in source/.
""")
    tz = os.path.join(out, f"C5CAST-pi-{ver}.tar.gz")
    with tarfile.open(tz, "w:gz") as tf:
        for d, _, fs in os.walk(pt):
            for f in fs:
                fp = os.path.join(d, f); ti = tf.gettarinfo(fp, os.path.join("C5CAST-pi", os.path.relpath(fp, pt)).replace("\\", "/"))
                ti.mode = 0o755 if f.endswith(".sh") else 0o644; ti.uid = ti.gid = 0; ti.uname = ti.gname = ""
                with open(fp, "rb") as fh: tf.addfile(ti, fh)
    print("zip:   ", tz, f"({os.path.getsize(tz)//1024} KiB)")
