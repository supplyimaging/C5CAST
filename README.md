<img src="host/c5cast.png" width="96" align="right" alt="C5CAST icon">

# C5CAST

**A live-camera amateur TV transmitter on a Waveshare ESP32-C5-Zero, for 13 cm and 6 cm.**

A Windows PC or a Raspberry Pi encodes a camera (or a test card) to H.265 + AAC and sends it over USB. The ESP32-C5 turns it
into a **DVB-S2 QPSK 3/4** signal, using its Wi-Fi radio as the modulator. You run it from a control panel in the browser, or
from a full-screen panel on a Raspberry Pi 7-inch touchscreen.

    camera -> ffmpeg (H.265 + AAC, MPEG-TS) -> USB -> ESP32-C5 (DVB-S2 + RF)

![Touchscreen panel: transmit page and configuration page](docs/touch-preview.png)

The DVB-S2 engine and the RF code are the work of **Luigi D'Arcangelo, IZ7PDX**, from the
[ESP32-C5 13/6 cm DATV beacon](https://github.com/Photoluis/ESP32-C5_13-6CM_pdx-datv-beacon). C5CAST adds the USB video input,
the control panels and the Raspberry Pi version.

## Before you transmit

You need an amateur radio licence, and you are responsible for what you transmit. Test into a dummy load first. Fit a band-pass
filter before any amplifier or antenna, and check harmonics and spurious output: they have **not** been measured for this
project yet. Stay inside your licence and band plan.

The panel tunes 2300-2450 MHz and 5650-5850 MHz, and asks for confirmation outside the UK amateur allocations. Allocations in
other countries differ.

## Status

This is a **test version, 0.4 test build 7**. Reports from other amateurs are welcome under **Issues**.

- 125, 250 and 333 kS were received on 13 cm with a Portsdown 4 and Ryde, using an earlier 0.4 test build on a Raspberry Pi.
- The later builds add English board messages, band limits, a firmware clean-up and the icon. On-air results for them are not
  recorded here yet.
- Still to do: harmonic and filter measurements, and a run of more than 15 minutes.

## What you need

- A Waveshare **ESP32-C5-Zero** and a USB data cable
- Windows 10 or 11, or a Raspberry Pi 4 or 5 with 64-bit Raspberry Pi OS (desktop version)
- A USB camera, or the Pi camera module on a Pi. A test card is built in.

## Windows

1. Download this repository (**Code > Download ZIP**) and unpack it.
2. Double-click **Start C5CAST.bat**. The first run installs Python, ffmpeg and two Python packages if they are missing, and may
   ask you to run it again.
3. The panel opens at <http://127.0.0.1:8750>. Plug in the board, open **Flash the C5 board** and press **Flash C5 board**. Tick
   the erase box for a first install.
4. Choose the camera and microphone, enter your callsign, set the band, frequency and symbol rate, raise the level from 0 and
   press **Start**.

**Add desktop icon.bat** puts a C5CAST shortcut on your desktop.

## Raspberry Pi

```
git clone https://github.com/supplyimaging/C5CAST.git
cd C5CAST
bash pi/install-pi.sh          # add --kiosk to open the touch panel at every boot
```

Log out and in again, or reboot, then start **C5CAST** or **C5CAST Touch** from the desktop. Flash the board from the panel the
first time. To check that the Pi can encode in real time, run `.venv/bin/python host/pitest.py`: 1.0x or more is fine. If it is
slower, start with `C5PRESET=superfast ./pi/start-c5cast.sh`.

## Settings

| Symbol rate | Picture | Share of the channel rate used |
|---|---|---|
| 125 kS | 320x180, 10 fps | 100 % |
| 250 kS (default) | 480x270, 15 fps | 100 % |
| 333 kS | 640x360, 25 fps | 80 % (the board sustains about 83 %) |

**Aerial output** drives the board's antenna switch (GPIO26): as set on the board, the IPEX connector, or the onboard ceramic
aerial. It can only be changed while off air.

Optional environment variables:

| Variable | Effect |
|---|---|
| `C5PRESET` | x265 preset, default `veryfast` |
| `C5CAMSIZE`, `C5CAMFPS`, `C5CAMFMT` | Linux camera mode, default `640x360`, `30`, `mjpeg` |
| `C5PREVIEW=0` | switches the preview off |
| `C5RATE` | share of the channel rate used |
| `C5DUMP=file.ts` | saves the transport stream |
| `FFMPEG` | path to ffmpeg |

## Good to know

- The board restarts at the end of each 15-minute transmit segment to refresh its crystal-drift correction, which leaves a short
  gap.
- A Portsdown receiver sometimes needs its receive screen restarted to pick up a new transmission.
- The board stops transmitting by itself after 3 seconds without data.

## Building the firmware

Ready-built firmware is in `install/firmware`. To build your own, use ESP-IDF v6.1 (v6.1.1 made the included binary):

```
cd firmware
idf.py set-target esp32c5
idf.py build
```

Flash it only if the build ends with **Project build complete**. On Linux, `tools/build-firmware.sh` lists a setup that uses only
GitHub and PyPI. `make_install.py` puts a new build into `install/`, and `make_release.py` makes the Windows and Pi packages.

## What is where

| Folder | Contents |
|---|---|
| `host/` | control panel, touch panel and test tools |
| `pi/` | Raspberry Pi installer and launcher |
| `firmware/` | complete ESP32-C5 source, with the C5CAST changes |
| `patches/` | script that applies those changes to the original beacon source |
| `install/` | ready-built firmware and a web flasher page |
| `tools/` | firmware build script, and the original test card generator |

## Licence and credits

GPL-3.0, see [LICENSE](LICENSE).

- Beacon firmware, DVB-S2 engine, RF code and test cards: © 2026 Luigi D'Arcangelo, IZ7PDX.
- C5CAST: G8LCE. The changes to the original firmware are listed in [CHANGES.md](CHANGES.md).
