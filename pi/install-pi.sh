#!/bin/bash
# C5CAST on Raspberry Pi OS (64-bit): one-time setup. Run:  bash install-pi.sh   (add --kiosk to start the panel full-screen at every boot)
set -e
cd "$(dirname "$0")"
START="$PWD/start-c5cast.sh"
[ -d ../host ] && cd ..      # in the git repository this script is in pi/ and the panel in host/
ICON="$PWD/c5cast.png"; [ -f "$ICON" ] || ICON="$PWD/host/c5cast.png"
echo "Installing packages (needs the internet and your password)..."
sudo apt-get update
sudo apt-get install -y python3 python3-venv ffmpeg v4l-utils alsa-utils fonts-dejavu-core
sudo apt-get install -y rpicam-apps 2>/dev/null || sudo apt-get install -y libcamera-apps 2>/dev/null || echo "(no Pi camera tools: only USB cameras and test cards will be offered)"
command -v chromium >/dev/null || command -v chromium-browser >/dev/null || sudo apt-get install -y chromium || sudo apt-get install -y chromium-browser \
  || echo "WARNING: Chromium could not be installed. The touchscreen panel (C5CAST Touch) needs it."
python3 -m venv --system-site-packages .venv
.venv/bin/pip install --quiet pyserial esptool
sudo usermod -aG dialout,video,audio "$USER"
chmod +x "$START"
mkdir -p ~/.local/share/applications
cat > ~/.local/share/applications/c5cast.desktop <<EOF
[Desktop Entry]
Type=Application
Name=C5CAST
Comment=DATV transmitter control panel
Exec=$START
Icon=$ICON
Terminal=true
Categories=HamRadio;
EOF
mkdir -p ~/Desktop && cp ~/.local/share/applications/c5cast.desktop ~/Desktop/ && chmod +x ~/Desktop/c5cast.desktop 2>/dev/null || true
sed 's|^Name=.*|Name=C5CAST Touch|; s|^Exec=.*|Exec='"$START"' --kiosk|; s|^Terminal=.*|Terminal=false|' ~/.local/share/applications/c5cast.desktop > ~/.local/share/applications/c5cast-touch.desktop
cp ~/.local/share/applications/c5cast-touch.desktop ~/Desktop/ && chmod +x ~/Desktop/c5cast-touch.desktop 2>/dev/null || true
if [ "$1" = "--kiosk" ]; then
  mkdir -p ~/.config/autostart
  sed 's|^Exec=.*|Exec='"$START"' --kiosk|; s|^Terminal=.*|Terminal=false|' ~/.local/share/applications/c5cast.desktop > ~/.config/autostart/c5cast.desktop
  echo "Kiosk mode: the panel will open full-screen at every boot."
fi
echo
echo "Done. Log out and in again (or reboot) so the USB and camera permissions apply, then start C5CAST from the menu or the desktop icon."
