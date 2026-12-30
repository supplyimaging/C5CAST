"""analyze_ts.py - PC-only check of a recorded transport stream (made with C5DUMP).
Shows the real data rate per second, how big the video frames are, and how far
the picture timestamps lead the clock (a decoder freezes when that lead runs out).
Usage: py analyze_ts.py file.ts"""
import sys, bisect
d = open(sys.argv[1], "rb").read()
n = len(d) // 188
bad = sum(1 for i in range(n) if d[i*188] != 0x47)
print(f"{n} packets, {n*188} bytes, bad sync {bad}")
pcrs = []; pes = []; pids = {}
for i in range(n):
    p = d[i*188:(i+1)*188]
    pid = ((p[1] & 0x1F) << 8) | p[2]; afc = (p[3] >> 4) & 3
    pids[pid] = pids.get(pid, 0) + 1
    if afc & 2 and p[4] >= 7 and p[5] & 0x10:
        base = (p[6] << 25) | (p[7] << 17) | (p[8] << 9) | (p[9] << 1) | (p[10] >> 7)
        pcrs.append((i, base * 300 + (((p[10] & 1) << 8) | p[11])))
    if p[1] & 0x40 and afc & 1:
        o = 4 + (1 + p[4] if afc & 2 else 0)
        if p[o:o+3] == b"\x00\x00\x01" and 0xE0 <= p[o+3] <= 0xEF and p[o+7] & 0x80:
            b = p[o+9:o+14]
            pts = (((b[0] >> 1) & 7) << 30) | (b[1] << 22) | ((b[2] >> 1) << 15) | (b[3] << 7) | (b[4] >> 1)
            pes.append((i, pts))
print("PIDs (packets):", {hex(k): v for k, v in sorted(pids.items())})
if len(pcrs) < 3 or len(pes) < 3: sys.exit("not enough PCR/video data")
vpid = None
# video PID = the PID of the first video PES start
i0 = pes[0][0]; vpid = ((d[i0*188+1] & 0x1F) << 8) | d[i0*188+2]
# frame sizes: video-pid packets between PES starts
starts = [i for i, _ in pes] + [n]
sizes = []
for a, b in zip(starts, starts[1:]):
    sizes.append(sum(1 for k in range(a, b) if (((d[k*188+1] & 0x1F) << 8) | d[k*188+2]) == vpid) * 184 * 8 / 1000)
idx = [i for i, _ in pcrs]; val = []
off = 0; last = None
for _, v in pcrs:                       # unwrap the 33-bit (x300) counter
    if last is not None and v + off < last - 1e12: off += (1 << 33) * 300
    val.append(v + off); last = v + off
def pcr_at(i):
    k = bisect.bisect_left(idx, i)
    if k <= 0: k = 1
    if k >= len(idx): k = len(idx) - 1
    i0_, i1_ = idx[k-1], idx[k]; v0, v1 = val[k-1], val[k]
    return v0 + (v1 - v0) * (i - i0_) / max(1, i1_ - i0_)
t_end = (val[-1] - val[0]) / 27e6
print(f"duration by PCR {t_end:.1f} s -> average {n*188*8/t_end/1000:.0f} kb/s on the wire (this is the channel rate being filled)")
sec = {}
for i in range(n):
    pid = ((d[i*188+1] & 0x1F) << 8) | d[i*188+2]
    if pid == 0x1FFF: continue
    t = int((pcr_at(i) - val[0]) / 27e6); sec[t] = sec.get(t, 0) + 188 * 8
r = [v / 1000 for k, v in sorted(sec.items())][1:-1] or [0]
print(f"real (non-null) rate per second: min {min(r):.0f} avg {sum(r)/len(r):.0f} max {max(r):.0f} kb/s")
print(f"null packets: {100.0*pids.get(0x1FFF,0)/n:.0f}% of the stream")
lead = [(pts - pcr_at(i) / 300) / 90.0 for i, pts in pes]
lead.sort()
print(f"video frames {len(pes)}, {len(pes)/t_end:.1f} per second")
print(f"picture time minus clock (ms): min {lead[0]:.0f}  5% {lead[len(lead)//20]:.0f}  median {lead[len(lead)//2]:.0f}  max {lead[-1]:.0f}")
print(f"frames with less than 100 ms lead: {sum(1 for x in lead if x < 100)}")
pt = sorted(p for _, p in pes)          # frames are stored in coding order, so sort by display time
gaps = [(b - a) / 90.0 for a, b in zip(pt, pt[1:])]
print(f"time between frames (ms): min {min(gaps):.0f} max {max(gaps):.0f} (15 fps = 67)")
s2 = sorted(sizes, reverse=True)
print("largest frames (kbit):", [round(x) for x in s2[:5]], " average", round(sum(sizes)/len(sizes)))

# second-by-second view of the first 15 s (what a receiver sees while it settles)
print("\nfirst 15 s, one line per second of stream time:")
print(" sec  frames  real kb/s  null%  min lead ms")
by = {}
for i in range(n):
    t = int((pcr_at(i) - val[0]) / 27e6)
    if t > 14: break
    pid = ((d[i*188+1] & 0x1F) << 8) | d[i*188+2]
    b = by.setdefault(t, [0, 0, 0, []])
    b[0] += 1
    if pid != 0x1FFF: b[1] += 1
for k, (i, pts) in enumerate(pes):
    t = int((pcr_at(i) - val[0]) / 27e6)
    if t <= 14: by.setdefault(t, [0, 0, 0, []])[3].append((pts - pcr_at(i) / 300) / 90.0)
    tp = int((pts - pt[0]) / 90000)          # frames counted by display time, so bursts of data do not distort the count
    if tp <= 14: by.setdefault(tp, [0, 0, 0, []])[2] += 1
for t in sorted(by):
    tot, real, fr, ld = by[t]
    print(f" {t:3d}  {fr:6d}  {real*188*8/1000:9.0f}  {100.0*(tot-real)/max(1,tot):5.0f}  {min(ld) if ld else float('nan'):9.0f}")
