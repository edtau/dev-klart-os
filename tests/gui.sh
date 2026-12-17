#!/bin/bash
set -eu
trap 'labwc --exit' EXIT
ls /usr/lib/x86_64-linux-gnu/girepository-1.0/ | grep -Ei 'xfw|xfce|layer'
python3 - <<'PY'
import gi
gi.require_version("Gtk","3.0")
gi.require_version("GtkLayerShell","0.1")
from gi.repository import Gtk, GtkLayerShell
import glob, importlib
for file in glob.glob('/usr/lib/*/girepository-1.0/*[Xx]f*.typelib'):
    name = file.split('/')[-1].split('-')[0]
    mod = importlib.import_module('gi.repository.' + name)
    if hasattr(mod, 'Screen'):
        print(name, dir(mod.Screen),dir(mod.Window))
        print(mod.Window.activate.__doc__, mod.Window.set_minimized.__doc__)
assert GtkLayerShell.is_supported()
PY
grim evidence/initial.png
touch evidence/done
