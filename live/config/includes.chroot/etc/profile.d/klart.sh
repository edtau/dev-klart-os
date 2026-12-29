# Start only on local VT1. Never auto-login an installed user.
if [ "$(id -u)" != 0 ] && [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] &&
   [ "$(tty 2>/dev/null)" = /dev/tty1 ] && [ -n "${XDG_RUNTIME_DIR:-}" ]; then
    export XDG_SESSION_TYPE=wayland  # klart-session sets XDG_CURRENT_DESKTOP.
    export XKB_DEFAULT_LAYOUT=se
    # Qt programs: fonts and file dialogs from GTK 3; klart-session switches to qt5ct for KLART's colours.
    export QT_QPA_PLATFORMTHEME=gtk3 QT_QPA_PLATFORM='wayland;xcb'
    # Flutter runs web apps in Chrome: Chromium from Program, for VSCodium and every terminal.
    if [ -z "${CHROME_EXECUTABLE:-}" ] && [ -x /usr/bin/chromium ]; then export CHROME_EXECUTABLE=/usr/bin/chromium; fi
    if [ -S "$XDG_RUNTIME_DIR/bus" ]; then
        export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
        exec klart-session
    else
        exec dbus-run-session -- klart-session
    fi
fi
