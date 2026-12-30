#!/usr/bin/env python3
"""Replays a recorded transport stream (made with C5DUMP) through the board, no camera/ffmpeg.
 py replay.py file.ts "USB 13 2375000 250000 60 CALL" TSRATE_bps
TSRATE is the stream rate the panel printed (250 kS -> 325435, 333 kS -> 390000-ish: sr*1000*48128/33282*0.9)."""
import sys, time, serial, serial.tools.list_ports as lp
def port():
    for p in lp.comports():
        if p.vid == 0x303A: return p.device
def opn(wt):
    s = serial.Serial(); s.port = port(); s.baudrate = 115200; s.timeout = 0.3; s.write_timeout = wt
    s.dtr = False; s.rts = False; s.open(); return s
t0 = time.time()
def log(m): print(f"{time.time()-t0:5.1f}s {m}", flush=True)
data = open(sys.argv[1], "rb").read(); cmdline = sys.argv[2]; RATE = float(sys.argv[3])
secs = len(data) * 8.0 / RATE
log(f"file {len(data)} bytes = {secs:.1f} s at {RATE:.0f} b/s")
s = opn(5); s.write(("\n" + cmdline + "\n").encode())
end = time.time() + 5
while time.time() < end:
    l = s.readline().strip()
    if l: log("board: " + l.decode(errors="replace"))
    if b"OK USB" in l: break
s.close(); log("board rebooting, waiting 5 s"); time.sleep(5)
s = opn(10); log("reconnected, feeding")
from frame import Framer
fr = Framer()
pos = 0
t1 = time.time(); sent = 0; short = 0
while pos < len(data):
    try:
        blk = data[pos:pos + 188 * 16]; pos += len(blk); d0 = fr.frame(blk); w = s.write(d0); sent += w if w is not None else len(d0)
        if w is not None and w != len(d0): short += 1
    except Exception as e: log(f"WRITE FAILED: {e}"); break
    d = t1 + sent / (RATE / 8 * 64 / 63 * fr.rep) - time.time()
    if d > 0: time.sleep(d)
    n = s.in_waiting
    if n: log("board: " + s.read(n).decode(errors="replace").strip())
log(f"Windows accepted {sent} bytes ({short} short writes); stopped feeding. Board should stop transmitting in about 3 s.")
t2 = time.time()
while time.time() - t2 < 8:
    try:
        l = s.readline().strip()
        if l: log("board: " + l.decode(errors="replace"))
    except Exception as e: log(f"read error: {e}"); break
try: s.close()
except Exception: pass
log("asking the board for its saved report (it may have restarted, so this can take a while)")
deadline = time.time() + 75; got = False
while time.time() < deadline and not got:
    try:
        if not port(): time.sleep(1); continue
        r = opn(2); r.write(b"\nUSBREP\n"); buf = b""; t = time.time()
        while time.time() - t < 3:
            buf += r.read(r.in_waiting or 1)
            if any(x in buf for x in (b"USB REP END", b"USB REP empty", b"USB REP FINE", b"USB REP vuoto")): break
        r.close()
        txt = buf.decode(errors="replace")
        if "USB REP" in txt:
            got = True
            for l in txt.splitlines():
                if l.strip(): log("report: " + l.strip())
    except Exception: pass
    if not got: time.sleep(1.5)
if not got: log("no report received")
try:
    r = opn(2); r.dtr = False; r.rts = True; time.sleep(0.2); r.rts = False; r.close()
    log("board reset via RTS (stops any transmission); done")
except Exception as e: log(f"could not reset board: {e}")
