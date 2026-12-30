#!/usr/bin/env python3
"""Board probe: py probe.py            -> just listens for 45 s
                 py probe.py "USB 13 2375000 333000 30 CALL"  -> sends that command, then logs everything"""
import sys, time, serial, serial.tools.list_ports as lp
def port():
    for p in lp.comports():
        if p.vid == 0x303A: return p.device
def opn(p):
    s = serial.Serial(); s.port = p; s.baudrate = 115200; s.timeout = 0.3; s.dtr = False; s.rts = False; s.open(); return s
t0 = time.time()
def log(m): print(f"{time.time()-t0:5.1f}s {m}", flush=True)
p = port()
if not p: sys.exit("no ESP32 USB port found")
s = opn(p); log(f"open {p}")
if len(sys.argv) > 1: s.write(("\n" + sys.argv[1] + "\n").encode()); log("sent: " + sys.argv[1])
present = True; last = 0
while time.time() - t0 < 45:
    if time.time() - last > 0.5:
        now = bool(port()); last = time.time()
        if now != present: present = now; log("USB port " + ("BACK" if now else "GONE"))
    try:
        if s is None:
            if port(): time.sleep(0.4); s = opn(port()); log("reopened " + port())
            else: time.sleep(0.1)
            continue
        l = s.readline()
        if l: log("board: " + l.decode(errors="replace").rstrip())
    except Exception as e:
        log(f"read error: {e}")
        try: s.close()
        except Exception: pass
        s = None
log("done")
