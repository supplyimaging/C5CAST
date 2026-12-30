#!/usr/bin/env python3
"""Adds the C5CAST changes to a copy of the original beacon firmware (firmware\\ in this repository already has them).
Usage: py apply_patches.py <path-to-beacon-repo>\\firmware   (safe to run again; makes .orig backups)"""
import shutil, sys, os
root = sys.argv[1]; m = os.path.join(root, "main")
here = os.path.dirname(os.path.abspath(__file__)); src = os.path.join(here, "usb_mode.c")
if not os.path.isfile(src): src = os.path.join(here, "..", "firmware", "main", "usb_mode.c")
shutil.copy(src, os.path.join(m, "usb_mode.c"))
def edit(name, marker, old, new):
    p = os.path.join(m, name); raw = open(p, "rb").read().decode("utf-8", "surrogateescape")
    crlf = "\r\n" in raw; t = raw.replace("\r\n", "\n")
    if marker in t: print(name, "edit already applied:", marker[:40]); return
    if t.count(old) != 1: sys.exit(f"{name}: anchor not found exactly once:\n{old}")
    if not os.path.exists(p + ".orig"): shutil.copy(p, p + ".orig")
    t = t.replace(old, new)
    open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8", "surrogateescape")); print("patched", name)
edit("ts_mux.c", "pdx_usb_pass", "void pdx_mux_next(pdx_mux_t *m, uint8_t pkt[188])\n{\n",
     "void pdx_mux_next(pdx_mux_t *m, uint8_t pkt[188])\n{\n"
     "    { extern bool pdx_usb_pass(uint8_t *); if (pdx_usb_pass(pkt)) { m->n++; return; } }   /* USB passthrough */\n")
edit("main.c", "pdx_usb_run_if_pending(const pdx_bcn_cfg_t *)", "void app_main(void)\n{\n",
     "void pdx_usb_request(const char *);\nvoid pdx_usb_run_if_pending(const pdx_bcn_cfg_t *);\n\nvoid app_main(void)\n{\n")
edit("main.c", "pdx_usb_run_if_pending(&bcfg)", "    const int bm = pdx_bcn_boot_mode(&rb, &rc);\n",
     "    const int bm = pdx_bcn_boot_mode(&rb, &rc);\n    if (bm == PDX_BCN_BOOT_LAB) pdx_usb_run_if_pending(&bcfg);   /* USB mode: does not return */\n")
edit("main.c", "pdx_usb_request(p)", '        if (!strcmp(cmd, "INFO")) cmd_info();\n',
     '        if (!strcmp(cmd, "USB")) pdx_usb_request(p);\n        else if (!strcmp(cmd, "INFO")) cmd_info();\n')
edit("main.c", "pdx_usb_report", "void pdx_usb_request(const char *);\n", "void pdx_usb_request(const char *);\nvoid pdx_usb_report(void);\n")
edit("main.c", "USBREP", '        if (!strcmp(cmd, "USB")) pdx_usb_request(p);\n',
     '        if (!strcmp(cmd, "USB")) pdx_usb_request(p);\n        else if (!strcmp(cmd, "USBREP")) pdx_usb_report();\n')
edit("CMakeLists.txt", "usb_mode.c", '"chip_temp.c"', '"chip_temp.c" "usb_mode.c"')
edit("rf_c5.c", "extern bool pdx_usb_want_stop(void)", "static IRAM_ATTR __attribute__((noinline)) void stream_loop(",
     "extern bool pdx_usb_want_stop(void);\nextern void pdx_usb_poll(void);\n\nstatic IRAM_ATTR __attribute__((noinline)) void stream_loop(")
edit("rf_c5.c", "|| pdx_usb_want_stop())", "(j & 255u) == 0 && (~REG_READ(GPIO_IN_REG) & stop_mask)",
     "(j & 255u) == 0 && ((~REG_READ(GPIO_IN_REG) & stop_mask) || pdx_usb_want_stop())")
edit("rf_c5.c", "pdx_usb_poll();\n            const uint32_t sw", "const uint32_t sw = tsw + per;", "pdx_usb_poll();\n            const uint32_t sw = tsw + per;")
edit("rf_c5.c", "pdx_usb_ready", "pdx_mux_next(&live_mux, raw);",
     "{ extern bool pdx_usb_ready(void); if (!pdx_usb_ready()) return false; }   /* USB: wait for data instead of padding with nulls */\n                pdx_mux_next(&live_mux, raw);")
# USB mode: length of one transmit segment (the stock beacon uses 120 s). Env C5SEG (seconds) overrides; default 900 = 15 min.
import re
seg_ms = int(float(os.environ.get("C5SEG", "900")) * 1000)
p = os.path.join(m, "rf_c5.h"); raw = open(p, "rb").read().decode("utf-8", "surrogateescape")
mt = re.search(r"#define PDX_S2_MS_MAX \d+u[^\r\n]*", raw)
if not mt: sys.exit("rf_c5.h: PDX_S2_MS_MAX not found")
line = f"#define PDX_S2_MS_MAX {seg_ms}u   /* USB: transmit segment length (stock: 120000) */"
if mt.group(0) == line: print("rf_c5.h segment length already", seg_ms, "ms")
else:
    if not os.path.exists(p + ".orig"): shutil.copy(p, p + ".orig")
    open(p, "wb").write((raw[:mt.start()] + line + raw[mt.end():]).encode("utf-8", "surrogateescape")); print("patched rf_c5.h: segment length", seg_ms, "ms")
# English console messages: swaps the Italian text strings of the original files (table in english.py). Comments and command names stay.
import english
for n in sorted(os.listdir(m)):
    if not n.endswith(".c") or n == "usb_mode.c": continue
    p = os.path.join(m, n); raw = open(p, "rb").read().decode("utf-8", "surrogateescape")
    t, k = english.translate(raw)
    if not k: continue
    if not os.path.exists(p + ".orig"): shutil.copy(p, p + ".orig")
    open(p, "wb").write(t.encode("utf-8", "surrogateescape")); print("English messages:", n, k)
print("done")
