# Start only on local VT1. Never auto-login an installed user.
if [ "$(id -u)" != 0 ] && [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] &&
   [ "$(tty 2>/dev/null)" = /dev/tty1 ] && [ -n "${XDG_RUNTIME_DIR:-}" ]; then
    export XDG_CURRENT_DESKTOP=labwc XDG_SESSION_TYPE=wayland
    export XKB_DEFAULT_LAYOUT=se
    if [ -S "$XDG_RUNTIME_DIR/bus" ]; then
        export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
        exec labwc
    else
        exec dbus-run-session -- labwc
    fi
fi
