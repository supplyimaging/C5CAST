# Changes to the original firmware

`firmware/` is a modified version of the [ESP32-C5 13/6 cm DATV beacon](https://github.com/Photoluis/ESP32-C5_13-6CM_pdx-datv-beacon)
by Luigi D'Arcangelo, IZ7PDX (GPL-3.0), taken at commit `2803bf8` of 24 November 2026. It was modified for C5CAST by G8LCE in
December 2026, last on 29 December 2026.

| File | Change |
|---|---|
| `main/usb_mode.c` | new: takes the video stream from USB |
| `main/main.c` | `USB` and `USBREP` commands, and the start of USB mode |
| `main/ts_mux.c` | passes the USB stream through in place of the built-in one |
| `main/rf_c5.c` | reads USB while transmitting, stops when the stream ends |
| `main/rf_c5.h` | transmit segment of 15 minutes in place of 2 |
| `main/CMakeLists.txt` | adds `usb_mode.c` |
| `main/*.c` | console messages translated from Italian to English |

`tools/monoscope/` and the two test cards in `install/firmware/` are unchanged from the original project.
