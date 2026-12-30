#!/bin/bash
# Starts the C5CAST control panel. With --kiosk it opens it full-screen on the touchscreen.
cd "$(dirname "$0")"
[ -d ../host ] && cd ..      # in the git repository this script is in pi/ and the panel in host/
PANEL=c5cast.py; [ -f "$PANEL" ] || PANEL=host/c5cast.py
[ -x .venv/bin/python ] || { echo "Run  bash install-pi.sh  first."; read -r -p "Press Enter"; exit 1; }
say() {   # show a message even when started from an icon, where there is no terminal
  echo "$1"
  [ -t 1 ] && return
  if command -v zenity >/dev/null; then zenity --error --title=C5CAST --width=420 --text="$1" && return; fi
  command -v x-terminal-emulator >/dev/null && x-terminal-emulator -e bash -c 'echo "$0"; read -r -p "Press Enter"' "$1"
}
if [ "$1" = "--kiosk" ]; then
  BR=$(command -v chromium || command -v chromium-browser)
  [ -n "$BR" ] || { say "C5CAST needs the Chromium browser for the touchscreen panel. Run  bash install-pi.sh  again with the internet connected."; exit 1; }
  C5NOBROWSER=1 .venv/bin/python "$PANEL" &
  PID=$!
  for i in $(seq 40); do (echo > /dev/tcp/127.0.0.1/8750) 2>/dev/null && break; sleep 0.5; done
  # its own profile, so a browser that is already open does not take over the window
  "$BR" --kiosk --noerrdialogs --disable-infobars --disable-pinch --no-first-run --password-store=basic \
        --user-data-dir="$HOME/.config/c5cast-browser" http://127.0.0.1:8750/touch &
  BPID=$!
  wait -n $PID $BPID                    # the close button ends the panel program; then close the browser too (or the other way round)
  kill $PID $BPID 2>/dev/null
else
  .venv/bin/python "$PANEL"
fi
