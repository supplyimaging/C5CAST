#!/usr/bin/env python3
"""C5CAST host: camera -> ffmpeg (H.265+AAC CBR MPEG-TS) -> USB -> ESP32-C5 beacon firmware.
Serves the control panel at http://127.0.0.1:8750   (GPL-3.0)
Windows (DirectShow cameras) and Linux / Raspberry Pi OS (V4L2 USB cameras, Pi camera module, ALSA audio).
Needs: pip install pyserial esptool ; ffmpeg (libx265) on PATH or set FFMPEG=path."""
import json, os, queue, re, shutil, socket, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import serial, serial.tools.list_ports
from frame import Framer
RATE = os.environ.get('C5RATE')   # optional override of the share of the channel rate used; default: 1.0 at 250 kS and below, 0.80 at 333 kS (measured: the board sustains about 83% of the nominal rate at 333 kS)

HERE = os.path.dirname(os.path.abspath(__file__))
def _find_ffmpeg():                     # FFMPEG env var, else an ffmpeg.exe next to this file (or in ffmpeg\\bin), else the PATH
    if os.environ.get("FFMPEG"): return os.environ["FFMPEG"]
    for p in (os.path.join(HERE, "ffmpeg.exe"), os.path.join(HERE, "ffmpeg", "bin", "ffmpeg.exe")):
        if os.path.isfile(p): return p
    return "ffmpeg"
FFMPEG = _find_ffmpeg()
DUMP = open(os.environ["C5DUMP"], "wb", buffering=0) if os.environ.get("C5DUMP") else None   # optional: save the TS
WIN = os.name == "nt"
PRESET = os.environ.get("C5PRESET", "veryfast")     # x265 preset; on a slow computer try superfast or ultrafast
def _font():
    if WIN: return "C\\:/Windows/Fonts/arial.ttf"
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
              "/usr/share/fonts/truetype/freefont/FreeSans.ttf"):
        if os.path.isfile(f): return f
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT = _font()
def scl(w, h):                   # scale to w x h; on Linux crop to the 16:9 shape so a 4:3 camera is not squashed
    return f"scale={w}:{h}" if WIN else f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
def cflags(): return 0x08000000 if WIN else 0
def _kill(p):
    for q in (p, getattr(p, "_feeder", None)):
        if q:
            try: q.kill()
            except Exception: pass
def spawn(cmd, feeder=None, **kw):
    """Start ffmpeg; for the Pi camera module a second program (rpicam-vid) feeds it raw frames."""
    f = subprocess.Popen(feeder, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) if feeder else None
    p = subprocess.Popen(cmd, stdin=f.stdout if f else subprocess.DEVNULL, creationflags=cflags(), **kw)
    if f: f.stdout.close(); p._feeder = f
    return p
S = {"err": "", "run": False, "msg": "idle", "sent": 0, "proc": None, "ser": None}

PAGE = r"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>C5CAST</title><link rel=icon type="image/png" href="/icon.png"><style>
:root{--ink:#16211d;--bg:#eef1ec;--line:#b9c4bb;--tx:#c8741a}
body{font:16px/1.45 Segoe UI,system-ui,sans-serif;background:var(--bg);color:var(--ink);max-width:34rem;margin:1.2rem auto;padding:0 1rem}
h1{font-size:1.5rem;margin:0}p.s{margin:.1rem 0 .6rem;color:#516058;font-size:.9rem}
label{display:block;margin:.55rem 0 .15rem;font-weight:600}label.chk{font-weight:400;margin:.5rem 0 0}label.chk input{width:auto;margin-right:.4rem}
select,input{width:100%;box-sizing:border-box;padding:.5rem;border:1px solid var(--line);border-radius:4px;background:#fff;font:inherit}
.r{display:flex;gap:.7rem}.r>div{flex:1;min-width:0}
button{margin-top:.8rem;width:100%;padding:.8rem;font:inherit;font-weight:700;border:0;border-radius:4px;background:var(--ink);color:#fff;cursor:pointer}
button:disabled{opacity:.4;cursor:not-allowed}button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid var(--tx)}
#st{margin-top:.7rem;padding:.6rem;border-left:6px solid var(--line);background:#fff;min-height:3rem}#st.on{border-color:var(--tx)}
#bw{margin-top:.5rem;font-size:.9rem;color:#516058}#bw.bad{border-left:6px solid var(--tx);background:#fff;padding:.5rem;color:inherit}
small{color:#516058;display:block;margin-top:.5rem;font-size:.8rem}
#pvbox{width:100%;max-width:360px;background:#000;color:#9aa8a0;font-size:.9rem;min-height:2rem}
#pv{display:block;width:100%}#pvmsg{padding:.6rem}
details{margin-top:.8rem;background:#fff;border:1px solid var(--line);padding:.5rem .8rem;border-radius:4px}summary{cursor:pointer;padding:.3rem 0}
pre{white-space:pre-wrap;font-size:.8rem;max-height:9rem;overflow:auto;background:#fff;border:1px solid var(--line);padding:.5rem}
.lvr{display:flex;align-items:center;gap:.5rem}button.sm{width:3.4rem;margin:0;padding:.4rem 0;font-size:1.5rem;line-height:1.2;flex:none}
input[type=range]{-webkit-appearance:none;appearance:none;background:transparent;border:0;padding:0;height:2.6rem;flex:1}
input[type=range]::-webkit-slider-runnable-track{height:.7rem;background:#cfd8d1;border-radius:.35rem}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:2.4rem;height:2.4rem;border-radius:50%;background:var(--ink);margin-top:-.85rem;border:3px solid #fff;box-shadow:0 0 0 1px var(--ink)}
input[type=range]::-moz-range-track{height:.7rem;background:#cfd8d1;border-radius:.35rem}
input[type=range]::-moz-range-thumb{width:2rem;height:2rem;border-radius:50%;background:var(--ink);border:3px solid #fff}
input[type=range]:disabled{opacity:.45}
@media(min-width:700px){body{max-width:none;margin:.5rem;padding:0 .5rem}main{display:grid;grid-template-columns:1fr 372px;gap:1.2rem;align-items:start}p.s{display:none}h1{margin-bottom:.2rem}}
@media(pointer:coarse){select,input:not([type]),input[type=number]{padding:.65rem}button{padding:.95rem}input[type=checkbox]{transform:scale(1.5)}label.chk input{margin:0 .7rem 0 .3rem}}
</style>
<main><section id=L><h1>C5CAST</h1><p class=s>Camera to DVB-S2 on the ESP32-C5. Licensed amateurs only; test on a dummy load first.</p>
<label for=call>Callsign</label><input id=call autocomplete=off autocapitalize=characters style="text-transform:uppercase">
<div class=r><div><label for=band>Band</label><select id=band><option value=13>13 cm</option><option value=6>6 cm</option></select></div>
<div><label for=freq>Frequency (MHz)</label><input id=freq type=number step=0.001 value=2395></div></div>
<div id=bw><span id=bmsg></span><label class=chk id=oobl><input type=checkbox id=oob> Transmit here anyway: I am using a dummy load, or my own licence covers this frequency</label></div>
<div class=r><div><label for=sr>Symbol rate (kS)</label><select id=sr><option>250<option>333<option>125</select></div>
<div><label for=ant>Aerial output</label><select id=ant><option value="">As set on the board</option><option value=1>IPEX connector</option><option value=0>Onboard ceramic aerial</option></select></div></div>
<label for=lvl>Output level <span id=lv>0</span></label>
<div class=lvr><button class=sm type=button id=lm aria-label="Level down">&minus;</button><input id=lvl type=range min=0 max=100 value=0><button class=sm type=button id=lp aria-label="Level up">+</button></div>
<div class=r><div><label for=cam>Camera</label><select id=cam></select></div><div><label for=mic>Microphone</label><select id=mic><option value="">Silence</option></select></div></div>
</section><section id=R>
<div id=pvbox><img id=pv alt="" style="display:none"><div id=pvmsg>no preview yet</div></div>
<label class=chk><input type=checkbox id=pvon checked> Show preview (the picture sent to the encoder)</label>
<button id=go disabled>Start</button><div id=st>idle</div>
<small>Level starts at 0 and Start stays disabled until you raise it. Tuning range: 13 cm 2300&ndash;2450, 6 cm 5650&ndash;5850 MHz. UK amateur bands: 2310&ndash;2350, 2390&ndash;2450, 5650&ndash;5680, 5755&ndash;5765, 5820&ndash;5850 MHz (Foundation: 2400&ndash;2450, and not above 5830). Check your own licence.</small>
<details id=fl><summary><b>Flash the C5 board</b> (first install or firmware update)</summary>
<p><small>Plug the Waveshare ESP32-C5-Zero into a USB port of this computer. This writes the C5CAST firmware that came with this panel. Not while on air.</small></p>
<label class=chk><input type=checkbox id=fler checked> Erase the board first (recommended for a first install; it also clears saved settings)</label>
<button id=flgo type=button style="margin-top:.6rem">Flash C5 board</button><pre id=fllog style="display:none"></pre></details>
</section></main>
<script>
const $=i=>document.getElementById(i);let on=false,busy=false;
fetch('/api/devices').then(r=>r.json()).then(d=>{if(d.error)$('st').textContent=d.error;$('cam').add(new Option('Test card: colour bars','@bars'));$('cam').add(new Option('Test card: moving pattern','@moving'));const o=v=>Array.isArray(v)?new Option(v[0],v[1]):new Option(v,v);d.video.forEach(v=>$('cam').add(o(v)));d.audio.forEach(v=>$('mic').add(o(v)));restore();chk();pvstart()});
$('band').onchange=()=>{$('freq').value=$('band').value=='13'?2395:5762.5;$('oob').checked=false};
const TUNE=__TUNE__,UK=__UK__;      // MHz, filled in from the lists in c5cast.py
function where(){const f=+$('freq').value,h=+$('sr').value*0.000675,[a,b]=TUNE[$('band').value];      // h: half the width of the signal
 if(!(f>=a&&f<=b))return 2;return UK.some(([x,y])=>f-h>=x&&f+h<=y)?0:1}
function warn(){const w=where(),[a,b]=TUNE[$('band').value];$('bw').className=w?'bad':'';$('oobl').style.display=w==1?'flex':'none';$('oob').disabled=on||busy;
 $('bmsg').textContent=w==2?`The board tunes ${a} to ${b} MHz on this band.`:w?'Outside the UK amateur bands (or too close to an edge for this symbol rate).':'Inside a UK amateur band.';
 return w==0||(w==1&&$('oob').checked)}
$('freq').addEventListener('input',()=>{$('oob').checked=false;chk()});['band','sr'].forEach(i=>$(i).addEventListener('change',()=>{$('oob').checked=false;chk()}));$('oob').onchange=()=>chk();
let pvTry=0;
function pvstart(){if(on||busy||!$('pvon').checked||!$('cam').value)return;pvTry=Date.now();
 fetch('/api/preview',{method:'POST',body:JSON.stringify({cam:$('cam').value,call:$('call').value.trim().toUpperCase(),sr:$('sr').value})})}
['cam','sr'].forEach(i=>$(i).addEventListener('change',pvstart));$('call').addEventListener('change',pvstart);
$('pvon').onchange=()=>{if($('pvon').checked)pvstart();else{fetch('/api/preview/stop',{method:'POST',body:'{}'});$('pv').style.display='none';$('pvmsg').style.display='block';$('pvmsg').textContent='preview off'}};
let pvBusy=false;
setInterval(()=>{if(pvBusy||!$('pvon').checked)return;pvBusy=true;const t=new Image();
 t.onload=()=>{$('pv').src=t.src;$('pv').style.display='block';$('pvmsg').style.display='none';pvBusy=false};
 t.onerror=()=>{pvBusy=false;if($('pv').style.display=='none'){$('pvmsg').style.display='block';$('pvmsg').textContent=on?'waiting for the first picture':'no picture yet (camera in use by another program?)'}};
 t.src='/api/frame.jpg?'+Date.now()},400);
$('lm').onclick=()=>{$('lvl').value=Math.max(0,+$('lvl').value-1);chk()};$('lp').onclick=()=>{$('lvl').value=Math.min(100,+$('lvl').value+1);chk()};
const KEEP=['call','band','freq','sr','ant','cam','mic'];
function keep(){try{const o={};KEEP.forEach(k=>o[k]=$(k).value);localStorage.setItem('c5cast',JSON.stringify(o))}catch(e){}}
function restore(){try{const o=JSON.parse(localStorage.getItem('c5cast')||'{}');KEEP.forEach(k=>{const e=$(k);if(o[k]===undefined)return;if(e.options&&![...e.options].some(x=>x.value==o[k]))return;e.value=o[k]})}catch(e){}}
KEEP.forEach(k=>$(k).addEventListener('change',keep));$('call').addEventListener('input',keep);
function chk(){const fok=warn();$('lv').textContent=$('lvl').value+(on?' (on air)':'');$('lvl').disabled=$('lm').disabled=$('lp').disabled=on||busy;$('ant').disabled=on||busy;$('go').disabled=busy||(!on&&$('fllog').dataset.run=='1')||(!on&&(+$('lvl').value==0||!$('call').value.trim()||!$('cam').value||!fok))}
['lvl','call','cam'].forEach(i=>$(i).oninput=chk);
$('go').onclick=async()=>{if(!on){busy=true;chk()}const u=on?'/api/stop':'/api/start';const b=on?{}:{pv:$('pvon').checked,call:$('call').value.trim().toUpperCase(),band:$('band').value,freq:$('freq').value,oob:$('oob').checked,sr:$('sr').value,level:$('lvl').value,ant:$('ant').value,cam:$('cam').value,mic:$('mic').value};
 const r=await fetch(u,{method:'POST',body:JSON.stringify(b)});chk()};
$('flgo').onclick=async()=>{const r=await (await fetch('/api/flash',{method:'POST',body:JSON.stringify({erase:$('fler').checked})})).json();if(r.error){$('fllog').style.display='block';$('fllog').textContent=r.error}};
setInterval(async()=>{const s=await (await fetch('/api/status')).json();on=s.run;busy=s.busy;const f=s.fl;$('flgo').disabled=on||busy||f.run;
 if(f.log){$('fllog').style.display='block';if($('fllog').textContent!=f.log){$('fllog').textContent=f.log;$('fllog').scrollTop=1e9}$('fl').open=true}
 $('fllog').dataset.run=f.run?'1':'0';if(f.run)$('flgo').textContent='Flashing...';else $('flgo').textContent='Flash C5 board';if(!on&&!busy&&!s.pv&&$('pvon').checked&&Date.now()-pvTry>6000)pvstart();$('go').textContent=on?'Stop':'Start';$('st').className=on?'on':'';
 $('st').textContent=s.msg+(on?' — '+(s.sent/1024|0)+' KiB sent':'');chk()},1000);
</script>"""

# Frequencies in MHz. TUNE: what the firmware accepts (usb_mode.c). UK: amateur allocations inside it, from the RSGB
# band plan pages, December 2026 (2300-2302 needs a notice of variation, so it is not listed). Both panels get these lists from here.
TUNE = {"13": [2300, 2450], "6": [5650, 5850]}
UK = [[2310, 2350], [2390, 2450], [5650, 5680], [5755, 5765], [5820, 5850]]
def check_freq(c):
    """Frequency in kHz, or an error: outside the tuning range, or outside the UK bands (signal width included) without the user's OK."""
    f = float(c["freq"]); lo, hi = TUNE["13" if c["band"] == "13" else "6"]; half = int(c["sr"]) * 0.000675       # roll-off 0.35
    if not lo <= f <= hi: raise RuntimeError(f"frequency must be {lo} to {hi} MHz on this band")
    if not c.get("oob") and not any(a <= f - half and f + half <= b for a, b in UK):
        raise RuntimeError(f"{f:g} MHz is outside the UK amateur bands: confirm it in the panel first")
    return round(f * 1000)
def fill(page): return page.replace("__TUNE__", json.dumps(TUNE)).replace("__UK__", json.dumps(UK))

def find_port():
    for p in serial.tools.list_ports.comports():
        if p.vid == 0x303A:  # Espressif native USB
            return p.device

NO_PORT = ("the C5 board was not found on USB. Unplug it, wait 5 seconds and plug it in again. If it is still not found, try another USB "
           "cable or port, or hold BOOT while plugging it in and then flash it")
def get_port(timeout=10):
    """The board's port, waiting a little: it disappears for a few seconds whenever the board restarts or is plugged in."""
    end = time.time() + timeout
    while True:
        p = find_port()
        if p and (WIN or os.access(p, os.R_OK | os.W_OK)): return p      # Linux: the port appears just before we may use it
        if time.time() > end:
            if p: raise RuntimeError(f"no permission to use {p}: log out and in again after running install-pi.sh, or reboot")
            raise RuntimeError(NO_PORT)
        time.sleep(0.2)

FL = {"run": False, "log": "", "rc": None}     # firmware flashing state

def fw_manifest():
    """The firmware that came with this panel: manifest.json (esp-web-tools format) next to this file, or in ..\\install."""
    for m in (os.path.join(HERE, "manifest.json"), os.path.join(HERE, "..", "install", "manifest.json")):
        if os.path.isfile(m):
            j = json.load(open(m)); base = os.path.dirname(m)
            parts = [(os.path.join(base, x["path"]), int(x["offset"])) for x in j["builds"][0]["parts"]]
            if all(os.path.isfile(f) for f, _ in parts): return j.get("version", "?"), parts
    return None

def flash(erase):
    def log(t):
        FL["log"] = (FL["log"] + t)[-6000:]
    try:
        fm = fw_manifest()
        if not fm: raise RuntimeError("firmware files (manifest.json and the firmware folder) not found next to the panel")
        port = get_port()
        ver, parts = fm
        log(f"C5CAST firmware {ver} -> {port}\n")
        base = [sys.executable, "-m", "esptool", "--chip", "esp32c5", "--port", port, "--baud", "460800"]
        steps = ([base + ["erase_flash"]] if erase else []) + [base + ["write_flash"] + [a for f, o in parts for a in (hex(o), f)]]
        for cmd in steps:
            pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  creationflags=0x08000000 if os.name == "nt" else 0)
            buf = b""
            while True:                                  # esptool draws progress with carriage returns: show whole lines only
                ch = pr.stdout.read(1)
                if not ch: break
                if ch in b"\r\n":
                    t = buf.decode(errors="replace").strip(); buf = b""
                    if t and not t.startswith("Writing at"): log(t + "\n")
                else: buf += ch
            if pr.wait():
                raise RuntimeError("esptool failed (is esptool installed: py -m pip install esptool ?); see the lines above")
        FL["rc"] = 0; log("\nDone. The board has restarted: wait a few seconds, then use Start.\n")
    except Exception as e:
        FL["rc"] = 1; log(f"\nFAILED: {e}\n")
    finally:
        FL["run"] = False

def devices():
    if not WIN: return devices_linux()
    try:
        r = subprocess.run([FFMPEG, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                           capture_output=True, text=True)
    except FileNotFoundError:
        return {"video": [], "audio": [], "error": "ffmpeg not found: install it (winget install Gyan.FFmpeg) or put ffmpeg.exe next to c5cast.py"}
    d = {"video": [], "audio": []}
    for m in re.finditer(r'"([^"]+)" \((video|audio)', r.stderr):
        d[m.group(2)].append(m.group(1))
    return d

PICAM = shutil.which("rpicam-vid") or shutil.which("libcamera-vid")
def devices_linux():
    """Cameras as [label, value] pairs: USB webcams (V4L2), the Pi camera module, and ALSA capture devices."""
    d = {"video": [], "audio": []}
    if not shutil.which(FFMPEG) and not os.path.isfile(FFMPEG): d["error"] = "ffmpeg not found: sudo apt install ffmpeg"
    try:
        out = subprocess.run(["v4l2-ctl", "--list-devices"], capture_output=True, text=True, timeout=10).stdout
        for blk in re.split(r"\n\s*\n", out):
            ls = blk.strip().splitlines()
            if not ls: continue
            name = re.sub(r"\s*\(.*\)\s*:?$", "", ls[0]).strip(); nodes = [l.strip() for l in ls[1:] if l.strip().startswith("/dev/video")]
            if re.search(r"bcm2835|rp1|pisp|rpivid|codec|isp|hevc|unicam|cfe", name, re.I): continue
            for n in nodes:                         # the first node that can capture video (the others are metadata)
                f = subprocess.run(["v4l2-ctl", "-d", n, "--list-formats"], capture_output=True, text=True, timeout=10).stdout
                if "[0]" in f: d["video"].append([f"{name} ({n})", n]); break
    except FileNotFoundError:
        d["error"] = d.get("error") or "v4l2-ctl not found: sudo apt install v4l-utils"
    except Exception: pass
    if PICAM: d["video"].append(["Raspberry Pi camera module", "@picam"])
    try:
        out = subprocess.run(["arecord", "-l"], capture_output=True, text=True, timeout=10).stdout
        for m in re.finditer(r"card (\d+): [^\[]*\[([^\]]*)\], device (\d+):", out):
            d["audio"].append([f"{m.group(2)} (hw:{m.group(1)},{m.group(3)})", f"plughw:{m.group(1)},{m.group(3)}"])
    except Exception: pass
    return d

def open_ser(port, wt):
    s = serial.Serial(); s.port = port; s.baudrate = 115200; s.timeout = 0.5; s.write_timeout = wt
    # Don't let the port open reset the chip. The C5 resets on RTS=1 with DTR=0. Linux raises both lines on open and pyserial then sets
    # DTR before RTS, so asking for DTR=0 there passes through the reset state: drop RTS first, and DTR only after that.
    s.dtr = not WIN; s.rts = False
    s.open()
    if not WIN: s.dtr = False
    return s

# What the board says, in the English firmware and in the Italian one it replaces (0.3 up to test 4). Keep both: a new panel may meet an old board.
SAID = {"restart": ("BEACON restart", "BEACON riavvio"), "ended": ("BEACON restart -> CONFIG", "BEACON riavvio -> CONFIG"),
        "silent": ("host silent 1", "host silenzioso 1"),
        "console": ("ERR command", "ERR comando", "ready (not transmitting)", "nessun comando trasmette")}
def said(what, text): return any(x in text for x in SAID[what])

def reset_board(ser):             # pulse EN via RTS: the only stop that works while the board ignores USB
    try:
        ser.dtr = False; ser.rts = True; time.sleep(0.2); ser.rts = False
    except Exception: pass

def expect(ser, what, ok=b"OK", timeout=20):
    end = time.time() + timeout; seen = []
    while time.time() < end:
        l = ser.readline().strip()
        if l: print("board:", l.decode(errors="replace")); seen.append(l.decode(errors="replace"))
        if ok in l: return
        if l.startswith(b"ERR USB"): raise RuntimeError(f"{what}: {l.decode(errors='replace')}")
    raise RuntimeError(f"{what}: no reply from board; last said: " + " | ".join(seen[-3:]))

def wait_port(timeout=30):
    end = time.time() + timeout
    t = time.time() + 2.5
    while find_port() and time.time() < t: time.sleep(0.1)     # the port drops while the board reboots
    while time.time() < end:
        p = find_port()
        if p and (WIN or os.access(p, os.R_OK | os.W_OK)):
            time.sleep(0.5); return p
        time.sleep(0.2)
    raise RuntimeError("the C5 board did not come back after restarting: unplug it, wait 5 seconds, plug it in again and press Start")

def settle(ser, secs=4):        # the board is rebooting: log what it says, then go on regardless
    end = time.time() + secs
    while time.time() < end:
        l = ser.readline().strip()
        if l:
            t = l.decode(errors="replace"); print("board:", t)
            if "USB READY" in t: break

PV = {"frame": b"", "n": 0, "proc": None}        # live preview: latest JPEG frame, frame counter, idle-preview ffmpeg
PVW = 360                                          # preview width in pixels
PV_OFF = os.environ.get("C5PREVIEW") == "0"        # C5PREVIEW=0 switches the preview off completely

def pv_listen():
    """ffmpeg sends small MJPEG frames to a loopback TCP port; the latest one is kept for the panel. Returns the port."""
    ls = socket.socket(); ls.bind(("127.0.0.1", 0)); ls.listen(1); ls.settimeout(40)
    port = ls.getsockname()[1]
    def run():
        try: conn, _ = ls.accept()
        except Exception: ls.close(); return
        ls.close(); buf = b""
        try:
            while True:
                d = conn.recv(65536)
                if not d: break
                buf += d
                while True:
                    a = buf.find(b"\xff\xd8")
                    if a < 0: buf = b""; break
                    e = buf.find(b"\xff\xd9", a + 2)
                    if e < 0: buf = buf[a:] if len(buf) - a < 4000000 else b""; break
                    PV["frame"] = buf[a:e + 2]; PV["n"] += 1; buf = buf[e + 2:]
        except Exception: pass
        finally: conn.close()
    threading.Thread(target=run, daemon=True).start()
    return port

def pv_stop():
    p = PV.get("proc"); PV["proc"] = None
    if p: _kill(p)

def pv_start(c):
    """Idle preview: the selected source through the same size, frame rate and overlay as the transmission."""
    pv_stop()
    if PV_OFF or S.get("run") or S.get("busy"): return
    cam = c.get("cam") or ""
    if not cam: return
    sr = int(c.get("sr") or 250); call = re.sub(r"[^A-Z0-9/]", "", (c.get("call") or "").upper()) or "CALL"
    w, h, fps = profile(sr)
    cmd, _, feeder = input_args(cam, None, w, h, fps, audio=False)
    vf = (f"fps=5,{scl(w, h)},drawtext=fontfile='{FONT}':text='{call} %{{gmtime\\:%X}} UTC':"
          f"x=8:y=8:fontsize={h//12}:fontcolor=white:box=1:boxcolor=black@0.5,scale={PVW}:-2")
    cmd += ["-vf", vf, "-an", "-c:v", "mjpeg", "-q:v", "7", "-f", "image2pipe", f"tcp://127.0.0.1:{pv_listen()}"]
    PV["proc"] = spawn(cmd, feeder, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def input_args(cam, mic, w, h, fps, audio=True):
    """ffmpeg input part for a camera or a built-in test card; returns (arguments, audio stream map, feeder command or None)."""
    ain_dev = (["-f", "dshow", "-i", f"audio={mic}"] if WIN else ["-f", "alsa", "-thread_queue_size", "512", "-i", mic]) if mic else None
    if cam.startswith("@") and cam != "@picam":              # built-in test card instead of a camera
        src = {"@bars": f"smptebars=size={w}x{h}:rate={fps}", "@moving": f"testsrc2=size={w}x{h}:rate={fps}"}[cam]
        cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-re", "-f", "lavfi", "-i", src]
        if audio: cmd += ain_dev or ["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono"]
        return cmd, "1:a", None
    if WIN:
        ain = f"video={cam}" + (f":audio={mic}" if mic and audio else "")
        cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-fflags", "+nobuffer", "-f", "dshow", "-rtbufsize", "256M", "-i", ain]
        if audio and not mic: cmd += ["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono"]
        return cmd, ("0:a" if mic else "1:a"), None
    feeder = None
    if cam == "@picam":                                      # libcamera: rpicam-vid writes raw frames, ffmpeg reads them from a pipe
        if not PICAM: raise RuntimeError("rpicam-vid not found: sudo apt install rpicam-apps")
        feeder = [PICAM, "-t", "0", "-n", "--width", str(w), "--height", str(h), "--framerate", str(fps), "--codec", "yuv420", "-o", "-"]
        cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p",
               "-video_size", f"{w}x{h}", "-framerate", str(fps), "-i", "pipe:0"]
    else:                                                    # USB webcam through V4L2
        cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-fflags", "+nobuffer", "-f", "v4l2", "-thread_queue_size", "64"]
        fmt = os.environ.get("C5CAMFMT", "mjpeg")
        if fmt != "none": cmd += ["-input_format", fmt]
        cmd += ["-video_size", os.environ.get("C5CAMSIZE", "640x360"), "-framerate", os.environ.get("C5CAMFPS", "30"), "-i", cam]
    if audio: cmd += ain_dev or ["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono"]
    return cmd, "1:a", feeder

def profile(sr):  # width, height, fps by symbol rate
    return (640, 360, 25) if sr >= 333 else (480, 270, 15) if sr >= 250 else (320, 180, 10)

def start(c):
    wait = S.get("cool", 0) - time.time()
    if wait > 0: S["msg"] = "starting: waiting for the board to restart"; time.sleep(wait)
    khz = check_freq(c)
    S["sid"] = sid = S.get("sid", 0) + 1
    pv_stop()                                                # the transmission needs the camera
    sr = int(c["sr"]); lvl = int(c["level"]); call = re.sub(r"[^A-Z0-9/]", "", c["call"].upper())
    if not call or not 1 <= lvl <= 100: raise RuntimeError("callsign and level 1-100 required")
    ts_nom = int(sr * 1000 * 48128 / 33282)   # DVB-S2 QPSK 3/4 normal frame + pilots: 32 TS packets / 33282 symbols
    ts = int(ts_nom * (float(RATE) if RATE else (0.80 if sr >= 333 else 1.0)))                   # the board builds frames ~10% slower than the nominal rate allows: stay below it, nulls pad the rest
    aud = 16000; vid = int(ts * 0.82) - aud    # ~18% left for PES/PSI/PCR overhead; tune on air
    w, h, fps = profile(sr)
    S["msg"] = "starting: looking for the C5 board"
    port = c.get("port") or get_port()
    amp = lvl * 3                         # panel level 1-100 -> firmware amplitude 3-300 (its maximum)
    S["msg"] = "starting: configuring board"
    ser = open_ser(port, 5); ser.reset_input_buffer(); S["ser"] = ser
    ant = str(c.get("ant", ""))                 # "" = as set on the board, "1" = IPEX connector, "0" = onboard ceramic
    line = f"\nUSB {13 if c['band'] == '13' else 6} {khz} {sr*1000} {amp} {call}{' ' + ant if ant in ('0', '1') else ''}\n".encode()
    for attempt in range(4):             # the board may still be booting after a reset
        ser.write(line)
        try: expect(ser, "usb command", b"OK USB", 3); break
        except RuntimeError:
            if attempt == 3: raise
    ser.close()
    S["msg"] = "starting: board rebooting into USB mode"
    ser = open_ser(wait_port(), 15); S["ser"] = ser      # so stop() can always reset the board
    settle(ser)
    S["msg"] = "starting: camera and encoder"
    vf = (f"fps={fps},{scl(w, h)},drawtext=fontfile='{FONT}':text='{call} %{{gmtime\\:%X}} UTC':"
          f"x=8:y=8:fontsize={h//12}:fontcolor=white:box=1:boxcolor=black@0.5")
    cam, mic = c["cam"], c.get("mic")
    cmd, amap, feeder = input_args(cam, mic, w, h, fps)
    pvport = None if (PV_OFF or c.get("pv") is False) else pv_listen()
    if pvport:                                               # the picture that goes to the encoder is also sent, small, to the panel
        cmd += ["-filter_complex", f"[0:v]{vf},split=2[v][p];[p]fps=5,scale={PVW}:-2[pv]", "-map", "[v]"]
    else:
        cmd += ["-vf", vf, "-map", "0:v"]
    if not WIN and mic: cmd += ["-af", "aresample=async=1:first_pts=0"]      # keep a sound card's clock in step with the video
    cmd += ["-c:v", "libx265", "-preset", PRESET, "-b:v", str(vid), "-x265-params",
            f"keyint={fps*2}:vbv-maxrate={vid//1000}:vbv-bufsize={vid//2000}:repeat-headers=1:log-level=error",
            "-c:a", "aac", "-b:a", str(aud), "-ar", "24000", "-ac", "1", "-map", amap,
            "-f", "mpegts", "-muxrate", str(ts), "-pcr_period", "20", "-pat_period", "0.2", "-mpegts_service_id", "1",
            "-metadata", f"service_name={call}", "-metadata", f"service_provider={call}", "-flush_packets", "1", "pipe:1"]
    if pvport: cmd += ["-map", "[pv]", "-an", "-c:v", "mjpeg", "-q:v", "7", "-f", "image2pipe", f"tcp://127.0.0.1:{pvport}"]
    proc = spawn(cmd, feeder, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    S.update(run=True, sent=0, msg=f"on air: {c['freq']} MHz, {sr} kS, TS {ts/1000:.0f} kb/s", ser=ser, err="", proc=proc)
    S["ok"] = S["msg"]
    def errs():
        for l in proc.stderr: S["err"] = (S["err"] + l.decode(errors="replace"))[-500:]
    threading.Thread(target=errs, daemon=True).start()
    threading.Thread(target=pump, args=(sid, proc, ser), daemon=True).start()

NULL16 = (bytes([0x47, 0x1F, 0xFF, 0x10]) + b"\xff" * 184) * 16     # 16 null TS packets

def pump(sid, proc, ser):
    msg = "idle"
    FR = Framer()
    q = queue.Queue()
    def rd():                                                # read ffmpeg in its own thread so a stalled source cannot block us
        try:
            while True:
                b = proc.stdout.read(188 * 16); q.put(b)
                if not b: return
        except Exception: q.put(b"")
    threading.Thread(target=rd, daemon=True).start()
    tail = ""
    try:
        while S["run"] and S["sid"] == sid:
            try: b = q.get(timeout=0.5); stalled = False
            except queue.Empty: b = NULL16; stalled = True   # no video for 0.5 s: send some padding so the board does not give up after 3 s
            if S["sid"] != sid: return                       # stopped on purpose while we waited
            if not b:
                time.sleep(0.5); print("ffmpeg:", S["err"])
                raise RuntimeError("ffmpeg stopped: " + S["err"].strip().replace("\n", " | ")[-300:])
            if stalled and S["run"]: S["msg"] = "on air, but the video source has stalled (sending padding)"
            elif S["run"] and S["msg"].startswith("on air, but"): S["msg"] = S["ok"]
            fb = FR.frame(b); ser.write(fb); S["sent"] += len(fb)
            if DUMP and not stalled: DUMP.write(b)
            n = ser.in_waiting
            if n:                                            # drain board logs, spot refusals
                d = ser.read(n).decode(errors="replace"); print("board:", d.strip()); tail = (tail + d)[-3000:]
                if said("ended", tail):       # the board ended the transmission itself: stop sending it data
                    raise RuntimeError("the board ended the transmission: " + (
                        "no video data reached it for 3 s (the video source stalled)" if said("silent", tail) else "see the board report above"))
                if said("console", tail):      # its ordinary console is answering, not the transmitter
                    raise RuntimeError("the C5 board left transmit mode (it restarted or ended the transmission early). "
                                       "If it happens again, check its USB cable and power, and try a lower level")
                if "ERR" in d: raise RuntimeError("board: " + d)
    except Exception as e:
        if S["sid"] != sid: return                           # we were stopped on purpose
        msg = f"stopped: {e}"
    if S["sid"] == sid: stop(msg)

def stop(msg="idle"):
    S["sid"] = S.get("sid", 0) + 1; S["run"] = False         # retires the old session's threads
    proc, ser = S.get("proc"), S.get("ser")
    S["proc"] = S["ser"] = None
    if proc: _kill(proc)
    if ser:
        # Let the board end the transmission itself (it does so ~3 s after the data stops), so it can print and save
        # its report and restart cleanly. A hard reset in mid-transmission is only the fallback.
        S["msg"] = "stopping: letting the board finish (about 4 s)"; done = False
        try:
            end = time.time() + 9
            while time.time() < end and not done:
                l = ser.readline().strip()
                if l:
                    t = l.decode(errors="replace"); print("board:", t)
                    if said("restart", t): done = True
        except Exception: pass
        if not done:
            print("board did not end by itself: hard reset"); reset_board(ser)
        try: ser.close()
        except Exception: pass
    S["cool"] = time.time() + 5                              # let the board reboot before the next Start
    S["msg"] = msg

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, body, ct="application/json"):
        b = body.encode(); self.send_response(200); self.send_header("Content-Type", ct + "; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def send_jpeg(self):
        b = PV["frame"]
        if not b: self.send_error(404); return
        self.send_response(200); self.send_header("Content-Type", "image/jpeg"); self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith("/api/frame.jpg"): self.send_jpeg()
        elif self.path == "/": self.send(fill(PAGE), "text/html")
        elif self.path == "/touch":                          # layout for the 7-inch touchscreen
            with open(os.path.join(HERE, "touch.html"), encoding="utf-8") as f: self.send(fill(f.read()), "text/html")
        elif self.path == "/icon.png":                       # browser tab icon
            try:
                with open(os.path.join(HERE, "c5cast.png"), "rb") as f: b = f.read()
            except OSError: self.send_error(404); return
            self.send_response(200); self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        elif self.path == "/api/devices": self.send(json.dumps(devices()))
        elif self.path == "/api/status": self.send(json.dumps({**{k: S[k] for k in ("run", "msg", "sent")}, "busy": bool(S.get("busy")),
                                                             "pv": bool(PV["proc"] and PV["proc"].poll() is None), "fl": FL}))
        else: self.send_error(404)
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if self.path == "/api/start" and not S["run"] and not S.get("busy"):
                S["busy"] = True
                try: start(body)
                finally: S["busy"] = False
            elif self.path == "/api/stop": stop()
            elif self.path == "/api/quit":                   # the touch panel's close button: end any transmission, then this program
                if FL["run"]: return self.send(json.dumps({"error": "not now: the board is being flashed"}))
                pv_stop(); stop(); threading.Timer(0.5, lambda: os._exit(0)).start()
            elif self.path == "/api/flash":
                if S["run"] or S.get("busy") or FL["run"]:
                    return self.send(json.dumps({"error": "not now: stop the transmission first" if S["run"] else "busy"}))
                pv_stop(); FL.update(run=True, log="", rc=None)
                threading.Thread(target=flash, args=(bool(body.get("erase")),), daemon=True).start()
            elif self.path == "/api/preview": pv_start(body)
            elif self.path == "/api/preview/stop": pv_stop()
        except Exception as e:
            stop(f"error: {e}")
        self.send("{}")

if __name__ == "__main__":
    print("C5CAST panel: http://127.0.0.1:8750  (Ctrl-C to quit)")
    if not os.environ.get("C5NOBROWSER"): threading.Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:8750")).start()
    try: ThreadingHTTPServer(("127.0.0.1", 8750), H).serve_forever()
    except KeyboardInterrupt: stop()
