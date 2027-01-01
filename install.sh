#!/usr/bin/env bash
# Install or update GameDeck for the current user.
#   ./install.sh          everything (asks for sudo once, for packages and USB access)
#   ./install.sh --user   only the app itself, no sudo
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dest="$HOME/.local/share/gamedeck"

if [[ "${1:-}" != "--user" ]]; then
  if command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y python3-venv avrdude libxcb-cursor0 libegl1 libopengl0
    # Only older PCSX2 AppImages need FUSE 2; the package name depends on the release
    sudo apt-get install -y libfuse2t64 || sudo apt-get install -y libfuse2 || true
  else
    echo "No apt here: make sure python3, avrdude and FUSE 2 are installed."
  fi
  sudo install -m 644 "$here/app/70-gamedeck.rules" /etc/udev/rules.d/70-gamedeck.rules
  sudo usermod -aG dialout "$USER" || true
  sudo udevadm control --reload
  sudo udevadm trigger --subsystem-match=tty
fi

mkdir -p "$dest" "$HOME/.local/bin" "$HOME/.local/share/applications" \
  "$HOME/.local/share/icons/hicolor/scalable/apps" "$HOME/Games/PS2"
[[ -x "$dest/venv/bin/python" ]] || python3 -m venv "$dest/venv"
"$dest/venv/bin/pip" install -q --disable-pip-version-check PySide6-Essentials pyserial psutil

rm -rf "$dest/app.new"
mkdir "$dest/app.new"
cp -r "$here/app/gamedeck" "$dest/app.new/"
rm -rf "$dest/app"
mv "$dest/app.new" "$dest/app"

cat > "$HOME/.local/bin/gamedeck" <<EOF
#!/bin/sh
export PYTHONPATH="$dest/app"
exec "$dest/venv/bin/python" -m gamedeck "\$@"
EOF
chmod +x "$HOME/.local/bin/gamedeck"
cp "$here/app/gamedeck/icon.svg" "$HOME/.local/share/icons/hicolor/scalable/apps/gamedeck.svg"
cat > "$HOME/.local/share/applications/gamedeck.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=GameDeck
Comment=PS2 games and controller settings
Exec=$HOME/.local/bin/gamedeck
Icon=gamedeck
Categories=Game;Settings;
StartupWMClass=gamedeck
EOF
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "GameDeck installed. Open it from the app menu or run: gamedeck"
