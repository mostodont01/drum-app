#!/bin/sh
# Install or update the app on a Debian 13 tablet. Run as root; safe to run again.
#   curl -fsSL https://raw.githubusercontent.com/mostodont01/drum-app/main/tablet/install.sh | sh
# The app runs straight from the git checkout with Debian's own PySide6 (no pip on the tablet).
set -eu
APP_USER=${APP_USER:-otos}
REPO=${REPO:-https://github.com/mostodont01/drum-app.git}
HOME_DIR=$(getent passwd "$APP_USER" | cut -d: -f6)
SRC=$HOME_DIR/.local/share/drumapp-src

export DEBIAN_FRONTEND=noninteractive
PACKAGES="git rsync python3-mutagen python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtqml
python3-pyside6.qtquick python3-pyside6.qtquickcontrols2 python3-pyside6.qtmultimedia python3-pyside6.qtnetwork
qml6-module-qtquick qml6-module-qtquick-window qml6-module-qtquick-layouts qml6-module-qtquick-shapes
qml6-module-qtquick-controls qml6-module-qtqml-workerscript fonts-noto-core"
missing=
for p in $PACKAGES; do dpkg -s "$p" >/dev/null 2>&1 || missing="$missing $p"; done
if [ -n "$missing" ]; then
    apt-get update -q
    # shellcheck disable=SC2086
    apt-get install -qy --no-install-recommends $missing
fi

as_user() { runuser -u "$APP_USER" -- env HOME="$HOME_DIR" "$@"; }
as_user mkdir -p "$HOME_DIR/.local/bin" "$HOME_DIR/.local/share/drumapp" "$HOME_DIR/drum-library"
if [ -d "$SRC/.git" ]; then
    as_user git -C "$SRC" fetch -q --depth 1 origin main
    as_user git -C "$SRC" reset -q --hard origin/main
else
    as_user git clone -q --depth 1 --branch main "$REPO" "$SRC"
fi
cat > "$HOME_DIR/.local/bin/drumapp" <<'WRAPPER'
#!/bin/sh
PYTHONPATH="$HOME/.local/share/drumapp-src/src" exec python3 -m drumapp "$@"
WRAPPER
chown "$APP_USER:" "$HOME_DIR/.local/bin/drumapp"
chmod 755 "$HOME_DIR/.local/bin/drumapp"
as_user "$HOME_DIR/.local/bin/drumapp" --version
