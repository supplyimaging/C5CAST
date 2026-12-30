#!/usr/bin/env python3
"""make_install.py - collect the files for the C5CAST web flasher (install/ folder).

Usage:  py make_install.py <beacon repo>\\docs\\install\\firmware  <idf build dir>  [<output folder>]
  e.g.  py make_install.py "D:\\...\\ESP32-C5_13-6CM_pdx-datv-beacon-main\\docs\\install\\firmware" C:\\c5build\\build

It takes bootloader, partition table and the program (pdx_c5_probe.bin) from YOUR build, and the two stored test-card
pictures (testcard_333k.bin, testcard_low_125k.bin) unchanged from the original beacon project, checks that everything
fits the partition table, and writes install/firmware/* and install/manifest.json. GPL-3.0."""
import hashlib, json, os, shutil, struct, sys

if len(sys.argv) < 3: sys.exit(__doc__)
up, build = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(here, "install")
fw = os.path.join(out, "firmware"); os.makedirs(fw, exist_ok=True)

src = {  # name in install/firmware : (source file, flash offset)
    "bootloader.bin":          (os.path.join(build, "bootloader", "bootloader.bin"),            0x2000),
    "partition-table.bin":     (os.path.join(build, "partition_table", "partition-table.bin"),  0x8000),
    "c5cast.bin":              (os.path.join(build, "pdx_c5_probe.bin"),                        0x10000),
    "testcard_333k.bin":       (os.path.join(up, "testcard_333k.bin"),                          0x290000),
    "testcard_low_125k.bin":   (os.path.join(up, "testcard_low_125k.bin"),                      0x340000),
}
for n, (p, _) in src.items():
    if not os.path.isfile(p): sys.exit(f"missing: {p}")

# the partition table is the authority: factory app and the 'symbols' data partition must match the offsets used here
pt = open(src["partition-table.bin"][0], "rb").read(); parts = {}
for i in range(0, len(pt) - 31, 32):
    e = pt[i:i + 32]
    if e[:2] != b"\xaa\x50": break
    off, size = struct.unpack("<II", e[4:12]); parts[e[12:28].split(b"\0")[0].decode()] = (off, size)
print("partition table:", {k: (hex(v[0]), hex(v[1])) for k, v in parts.items()})
fo, fs = parts.get("factory", (None, None)); so, ss = parts.get("symbols", (None, None))
if fo != 0x10000: sys.exit("partition table: factory app is not at 0x10000")
if so != 0x190000: sys.exit("partition table: 'symbols' partition is not at 0x190000")
limits = {"bootloader.bin": 0x8000 - 0x2000, "partition-table.bin": 0x1000, "c5cast.bin": fs,
          "testcard_333k.bin": 0x340000 - 0x290000, "testcard_low_125k.bin": so + ss - 0x340000}
parts_json = []
print(f"{'file':24} {'offset':>9} {'size':>9} {'room':>9}  sha256")
for n, (p, off) in src.items():
    d = open(p, "rb").read()
    if len(d) > limits[n]: sys.exit(f"{n} is {len(d)} bytes, only {limits[n]} fit at {hex(off)}")
    open(os.path.join(fw, n), "wb").write(d)
    parts_json.append({"path": "firmware/" + n, "offset": off})
    print(f"{n:24} {hex(off):>9} {len(d):9d} {limits[n]:9d}  {hashlib.sha256(d).hexdigest()[:12]}")
if os.path.isfile(os.path.join(up, "partition-table.bin")):
    same = open(os.path.join(up, "partition-table.bin"), "rb").read() == pt
    print("partition table identical to the original project's:", "yes" if same else "NO - check before releasing")
man = {"name": "C5CAST (ESP32-C5 DVB-S2 DATV transmitter, PC camera over USB)", "version": "0.4-test7",
       "new_install_prompt_erase": True,
       "builds": [{"chipFamily": "ESP32-C5", "parts": parts_json}]}
open(os.path.join(out, "manifest.json"), "w").write(json.dumps(man, indent=2) + "\n")
print("wrote", os.path.join(out, "manifest.json"))
