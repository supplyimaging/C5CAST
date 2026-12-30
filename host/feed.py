#!/usr/bin/env python3
"""Board-only test, no camera/ffmpeg.  py feed.py "USB 13 2375000 333000 120 CALL" [seconds]
Starts USB mode, feeds null TS packets at ~480 kb/s for N s, then stops. The board should stop ~3 s later."""
import sys, time, serial, serial.tools.list_ports as lp
def port():
    for p in lp.comports():
        if p.vid == 0x303A: return p.device
def opn(wt):
    s = serial.Serial(); s.port = port(); s.baudrate = 115200; s.timeout = 0.3; s.write_timeout = wt
    s.dtr = False; s.rts = False; s.open(); return s
t0 = time.time()
def log(m): print(f"{time.time()-t0:5.1f}s {m}", flush=True)
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 10
s = opn(5); s.write(("\n" + sys.argv[1] + "\n").encode())
end = time.time() + 5
while time.time() < end:
    l = s.readline().strip()
    if l: log("board: " + l.decode(errors="replace"))
    if b"OK USB" in l: break
s.close(); log("board rebooting, waiting 5 s"); time.sleep(5)
s = opn(10); log("reconnected, feeding")
seq = 0
def numbered(n):                      # null packets (PID 0x1FFF) carrying a counter, so the board can spot lost/repeated ones
    global seq
    out = bytearray()
    for _ in range(n):
        out += bytes([0x47, 0x1F, 0xFF, 0x10]) + seq.to_bytes(4, "big") + b"\xA5" + b"\xff" * 179; seq += 1
    return bytes(out)
from frame import Framer
fr = Framer()
chunks = len(sys.argv) > 3 and sys.argv[3] == "chunks"   # raw test: every byte of host USB packet k is k & 255
cidx = 0
if chunks:
    def numbered(n):
        global cidx
        out = bytearray()
        for _ in range(47): out += bytes([cidx & 255]) * 64; cidx += 1
        return bytes(out)
t1 = time.time(); sent = 0; short = 0
while time.time() - t1 < secs:
    try:
        d0 = numbered(16) if chunks else fr.frame(numbered(16)); w = s.write(d0); sent += w if w is not None else len(d0)
        if w is not None and w != len(d0): short += 1
    except Exception as e: log(f"WRITE FAILED: {e}"); break
    d = t1 + sent / (60000 if chunks else 60000 * 64 / 63 * fr.rep) - time.time()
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
