"""KLART file navigation and settings. This module does not import GTK."""
import errno
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata
import lang  # Every language with a file next to lang.py: Svenska, English, …
from lang import T
import palette
import rest
import wallpapers
import xdg

DEFAULTS = dict(dark=False, app_theme=True, hidden=False, compact=False, titles=True,
                right=False, wallpaper="", flat=False, motion=False,
                index_files=True, index_folders=[], search_memory=True, thumbs=True, scale=0,
                private_apps=["org.keepassxc.KeePassXC", "keepassxc"],
                # Empty: the model KLART recommends for this computer. One for each use (ai.SETTING).
                ai_text="", ai_code="", ai_see="", ai_talk="",
                ai_gpu="auto",  # auto: Ollama may use the graphics card; off: the processor only.
                # Light and dark: auto follows the clock. warm is the reading light.
                appearance="auto", light_from="07:00", dark_from="19:00", warm="auto", warm_k=4000,
                view="grid", tint=True, glass=True, terminal_glass=False, language="sv",  # view: Utforskaren's grid of pictures, or the list.
                theme="",  # Colour theme: "" is KLART's own, else a key in palette.THEMES.
                separate=False,  # Anteckningar and AI as programs of their own, not in the desktop's process.
                # The wallpaper pack ("" is one picture all day, "tema" the colour theme's own) and the
                # time of the day it shows. The desktop keeps phase, as it keeps dark; others follow.
                pack="", phase="dag",
                pad_natural=False, pad_tap=True,  # The touchpad: scroll as on a phone, tap to click (wayfire.py).
                rest=10,  # Minutes without a key or the pointer until the screens go dark and lock (rest.py). 0: never.
                # The order in Utforskaren, in every window: name, size or modified, and the other way round.
                sort="name", sort_reverse=False,
                begin=True,  # Klart: a letter on the empty desktop begins a page (blank.py).
                aside=False)  # Undan: the window in use in the middle, the others in the edges (aside.py).
FOLDERS = 32
SCALES = (0, 100, 125, 150, 175, 200, 250, 300)  # Percent; 0 is automatic. Same as display.CHOICES.
APP_ID = re.compile(r"[A-Za-z0-9._-]{1,128}")
MODEL_NAME = re.compile(r"[A-Za-z0-9._:/-]{0,160}")
CLOCK = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
CHOICES = {"appearance": ("auto", "light", "dark"), "warm": ("auto", "on", "off"), "view": ("grid", "list"),
           "language": lang.CODES, "ai_gpu": ("auto", "off"), "theme": ("", *palette.THEMES),
           "pack": wallpapers.PACK_CHOICES, "phase": wallpapers.PHASES, "sort": ("name", "size", "modified"),
           "rest": rest.MINUTES}
DIGITS, ACCENTS = re.compile("[0-9]+"), re.compile("[\u0300-\u036f]")
SWEDISH = str.maketrans("åäö", "{|}")  # The three signs after z in ASCII. In Unicode ä comes before å.
WARM = (3400, 4000, 4500, 5000)


def natural(name):
    """The key that sorts names as a person does: Sida 2 before Sida 10, é as e, and å, ä, ö last in
    that order. Plain text order puts ä before å and 10 before 2."""
    text = name.casefold()
    if not text.isascii():
        text = unicodedata.normalize("NFC", text).translate(SWEDISH)
        text = ACCENTS.sub("", unicodedata.normalize("NFD", text))
    return DIGITS.sub(lambda number: number[0].zfill(20), text)


def valid(key, value):
    default = DEFAULTS[key]
    if type(value) is not type(default):
        return False
    if key in CHOICES:
        return value in CHOICES[key]
    if key in ("light_from", "dark_from"):
        return bool(CLOCK.fullmatch(value))
    if key == "warm_k":
        return value in WARM
    if key.startswith("ai_"):
        return bool(MODEL_NAME.fullmatch(value)) and ".." not in value
    if isinstance(value, str):
        return "\0" not in value
    if key == "scale":
        return value in SCALES
    if key == "private_apps":
        return len(value) <= FOLDERS and all(isinstance(v, str) and APP_ID.fullmatch(v) for v in value)
    if isinstance(value, list):
        return len(value) <= FOLDERS and all(
            isinstance(v, str) and v.startswith("/") and "\0" not in v and v.isprintable()
            for v in value)
    return True


class Preferences:
    def __init__(self, path):
        self.path = path
        self.values = {k: list(v) if isinstance(v, list) else v for k, v in DEFAULTS.items()}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(raw, dict):
            for key in DEFAULTS:
                value = raw.get(key)
                if valid(key, value):
                    self.values[key] = value

    def reload(self):
        """Read the file again, for programs that follow the desktop's light and dark."""
        fresh = Preferences(self.path).values
        self.values.clear()
        self.values.update(fresh)

    def change(self, **updates):
        for key, value in updates.items():
            if key not in DEFAULTS or not valid(key, value):
                raise ValueError(key)
        new = {**self.values, **updates}
        self.path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        write_atomic(self.path, json.dumps(new, ensure_ascii=False), prefix="tmp")
        self.values.update(updates)


class History:
    def __init__(self, start):
        self.paths = [start]
        self.index = 0

    @property
    def path(self):
        return self.paths[self.index]

    def go(self, path, step=0):
        """Call only after successful enumeration so a failed path never traps Back."""
        if step:
            if not 0 <= self.index + step < len(self.paths):
                raise IndexError(step)
            self.index += step
        elif path != self.path:
            self.paths[self.index + 1:] = [path]
            self.index += 1
            if len(self.paths) > 100:
                self.paths.pop(0)
                self.index -= 1


def child(folder, name):
    if not name.strip() or name in (".", "..") or "/" in name or "\x00" in name:
        raise ValueError("Ange ett namn utan snedstreck.")
    target = folder / name
    if os.path.lexists(target):
        raise FileExistsError("Namnet används redan.")
    return target


def read_folder(folder, hidden):
    """Run off the GTK loop. Identify symlinks, with no target accessed."""
    result = []
    with os.scandir(folder) as entries:
        for entry in entries:
            if not hidden and entry.name.startswith("."):
                continue
            try:
                info = entry.stat(follow_symlinks=False)
                kind = 'folder' if entry.is_dir(follow_symlinks=False) else (
                    'link' if entry.is_symlink() else 'file')
                result.append((entry.name, kind, info.st_size, info.st_mtime))
            except OSError:
                continue
    return sorted(result, key=lambda row: (row[1] != 'folder', row[0].casefold()))


def visible(rows, query):
    needle = query.casefold().strip()
    return [row for row in rows if needle in row[0].casefold()]


def shelf_title(name, index, show_titles):
    """Keep title-free buttons distinct without disclosing window names to ATK."""
    title = " ".join((name or "").split()) if show_titles else ""
    return title or T("Fönster {n}", n=index + 1)


QT6 = ("obs",)  # Qt 6 programs from the store.


def app_environment(command, prefs):
    """Only opt known GTK 3 clients in, leaving other toolkits alone."""
    if not prefs["app_theme"] or not isinstance(command, str):
        return {}
    app = Path(command).name
    if app in QT6:  # Qt 6: KLART's palette through qt6ct, by its own name.
        return {"QT_QPA_PLATFORMTHEME": "qt6ct"}
    office = app in OFFICE
    if not office and app not in ("geany", "mypaint", "pitivi", "scratch",
                                  "nm-connection-editor", "wdisplays", "ristretto", "blueman-manager", "system-config-printer",
                                  # GTK 3 programs from the store (Program → Hämta fler).
                                  "thunderbird", "inkscape", "audacity", "xarchiver", "gimp"):
        return {}
    name = palette.gtk_theme_name()  # KLART, or KLART-c64 and the others for a colour theme.
    env = {"GTK_THEME": f"{name}:dark" if prefs["dark"] else name}
    if office:
        env["SAL_USE_VCLPLUGIN"] = "gtk3"
        if prefs["dark"]:
            env["GTK_THEME"] = f"{name}:office-dark"
    return env


OFFICE = ("libreoffice", "soffice", "swriter", "scalc")
OFFICE_SYMBOLS = {False: "sifr", True: "sifr_dark"}  # Dark symbols for light surfaces, and the other way round.
_OFFICE_ITEM = ('<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="SymbolStyle" oor:op="fuse">'
                "<value>{}</value></prop></item>")
_OFFICE_FILE = ('<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
                'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n'
                "{}\n</oor:items>\n")


def office_symbols(dark, existing=""):
    """LibreOffice's own settings (registrymodifications.xcu) with the symbols that can be seen: it
    draws them itself, dark ones on a dark toolbar otherwise. A set the person has chosen in
    LibreOffice is theirs, and every other setting stays."""
    want = OFFICE_SYMBOLS[bool(dark)]
    if not existing.strip():
        return _OFFICE_FILE.format(_OFFICE_ITEM.format(want)) if dark else existing
    found = re.search(r'(<item oor:path="/org\.openoffice\.Office\.Common/Misc"><prop oor:name="SymbolStyle"[^>]*>'
                      r"<value>)([^<]*)(</value>)", existing)
    if found:
        if found[2] not in OFFICE_SYMBOLS.values():
            return existing
        return existing[:found.start(2)] + want + existing[found.end(2):]
    if dark and "</oor:items>" in existing:
        return existing.replace("</oor:items>", _OFFICE_ITEM.format(want) + "\n</oor:items>")
    return existing


def before_start(command, prefs, user=None):
    """What has to be in place in a program's own files before it starts. LibreOffice writes its
    settings when it closes, so they are set when it is opened and not when the light changes.
    user: LibreOffice's folder for this person, when it is not the usual one."""
    if not prefs["app_theme"] or not isinstance(command, str) or Path(command).name not in OFFICE:
        return
    path = (user or xdg.config() / "libreoffice/4/user") / "registrymodifications.xcu"
    try:
        write_ini(path, lambda existing: office_symbols(prefs["dark"], existing))
    except OSError:
        pass  # It opens with the symbols it had.


GTK_KEYS = ("gtk-theme-name", "gtk-application-prefer-dark-theme", "gtk-decoration-layout")
# KLART LUFT: window controls on the right, never coloured Mac buttons on the left.
DECORATION = "gtk-decoration-layout=:minimize,maximize,close"


def gtk_settings(prefs, existing=""):
    """~/.config/gtk-3.0/settings.ini with KLART's two keys, keeping everything else the user set.

    The file reaches every GTK 3 program however it starts, from search, Utforskaren or a
    link. GTK 4 reads its own file, and Qt programs ignore it, so neither is affected.
    """
    theme = palette.gtk_theme_name() if prefs["app_theme"] else "Adwaita"
    dark = "true" if prefs["dark"] else "false"
    lines, seen, inside = [], False, False
    for line in existing.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            inside = stripped == "[Settings]"
            seen = seen or inside
        elif inside and stripped.split("=")[0].strip() in GTK_KEYS:
            continue
        lines.append(line)
        if inside and stripped == "[Settings]":
            lines += [f"gtk-theme-name={theme}", f"gtk-application-prefer-dark-theme={dark}", DECORATION]
    if not seen:
        lines = ["[Settings]", f"gtk-theme-name={theme}", f"gtk-application-prefer-dark-theme={dark}", DECORATION] + (
            [""] + lines if lines else [])
    return "\n".join(lines).rstrip("\n") + "\n"


def ini_keys(existing, group, values, keep=()):
    """Set keys in one [group] of an ini file and keep every other line.

    Keys in keep are written only if the file does not have them yet, so a choice the user
    made in the program itself survives.
    """
    lines, inside, seen, present = [], False, False, set()
    for line in existing.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            if inside:
                lines += [f"{k}={v}" for k, v in values.items() if k not in present]
            inside = stripped == f"[{group}]"
            seen = seen or inside
        elif inside and "=" in stripped:
            key = stripped.split("=")[0].strip()
            if key in values and key not in keep:
                if key not in present:
                    lines.append(f"{key}={values[key]}")
                present.add(key)
                continue
            present.add(key)
        lines.append(line)
    if inside:
        lines += [f"{k}={v}" for k, v in values.items() if k not in present]
    if not seen:
        lines = ([*lines, ""] if lines else []) + [f"[{group}]"] + [f"{k}={v}" for k, v in values.items()]
    return "\n".join(lines).rstrip("\n") + "\n"


def geany_settings(prefs, existing=""):
    """Geany follows light and dark. Font and a quiet window only on first start."""
    import palette
    return ini_keys(existing, "geany", {
        "color_scheme": palette.GEANY[bool(prefs["dark"])],
        "editor_font": f"{palette.MONO} 11",
        "sidebar_visible": "false",
        "msgwindow_visible": "false",
        "pref_toolbar_show": "false",
    }, keep=("editor_font", "sidebar_visible", "msgwindow_visible", "pref_toolbar_show"))


# VSCodium (KLART's code editor): what KLART sets once, and what follows light and dark always.
CODIUM_DEFAULTS = {
    "editor.fontFamily": "'JetBrains Mono', monospace", "editor.fontSize": 14, "editor.lineHeight": 22,
    "editor.minimap.enabled": False, "editor.renderWhitespace": "selection",
    "terminal.integrated.fontFamily": "JetBrains Mono", "workbench.startupEditor": "none",
    "workbench.editor.showIcons": False, "workbench.layoutControl.enabled": False,
    "window.commandCenter": False, "window.menuBarVisibility": "toggle",
    "telemetry.telemetryLevel": "off", "update.mode": "none", "extensions.autoCheckUpdates": False,
    # å, ä and ö are ordinary letters: never boxed as suspicious, not even in Restricted Mode.
    "editor.unicodeHighlight.nonBasicASCII": False,
}


def codium_settings(prefs, existing=""):
    """~/.config/VSCodium/User/settings.json: the KLART theme follows light and dark, and KLART's
    defaults are added once. Every other key stays. A file KLART cannot read (comments or broken
    JSON) is left alone: None."""
    import palette
    try:
        data = json.loads(existing) if existing.strip() else {}
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    for key, value in CODIUM_DEFAULTS.items():
        data.setdefault(key, value)
    # Only KLART's own themes are switched; a theme the person chose in VSCodium is theirs.
    if data.get("workbench.colorTheme") in (None, *palette.CODIUM.values()):
        data["workbench.colorTheme"] = palette.CODIUM[bool(prefs["dark"])]
    # A colour theme (Skog, C64): its colours for KLART's own two themes, and gone again with it.
    # What the person has written for other themes, or for all, stays.
    own = palette.codium_custom() if prefs.get("app_theme", True) else ({}, {})
    for key, colours in zip(("workbench.colorCustomizations", "editor.tokenColorCustomizations"), own):
        there = data.get(key, {})
        if not isinstance(there, dict):
            continue
        kept = {name: value for name, value in there.items() if name not in palette.CODIUM_SCOPES}
        if kept or colours:
            data[key] = {**kept, **colours}
        else:
            data.pop(key, None)
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def write_atomic(path, data, prefix=".klart-"):
    """All of the file or nothing: the new content goes to a temporary file in the same folder,
    which then takes the old one's place. A crash or a full disk never leaves half a file, and two
    writers at once never share a temporary file. The file is readable by its owner only."""
    path = Path(path)
    binary = isinstance(data, bytes)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=prefix)
    try:
        with os.fdopen(fd, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8"})) as out:
            out.write(data)
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def write_ini(path, make):
    try:
        existing = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        existing = ""
    text = make(existing)
    if text != existing:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, text)


def write_gtk_settings(prefs, path):
    try:
        existing = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        existing = ""
    text = gtk_settings(prefs, existing)
    if text != existing:
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, text, prefix=".settings")
    return text


def seed(source, target):
    """Copy KLART's default config for a program only if the user has none, never over theirs.

    foot and fuzzel own their files in /etc/xdg, so KLART's defaults go to the user's folder.
    """
    if target.exists() or target.is_symlink() or not source.is_file():
        return False
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".klart")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(source.read_bytes())
        os.link(tmp, target)  # Fails instead of replacing if the user created it meanwhile.
    except FileExistsError:
        return False
    finally:
        Path(tmp).unlink(missing_ok=True)
    return True


def retire_desktop(home, desktop, run):
    """KLART shows no files on the desktop, so a Skrivbord folder only collects clutter nobody sees.
    An empty one is removed and the XDG desktop folder pointed at home, which is how xdg-user-dirs
    is told not to make it again. A folder with anything in it is left alone: never lose a file.
    desktop: the current XDG desktop folder or None. run: runs a command list. Returns True if retired."""
    if desktop is None or Path(desktop) == Path(home):
        return False
    folder = Path(desktop)
    try:
        if folder.is_symlink() or (folder.exists() and (not folder.is_dir() or any(folder.iterdir()))):
            return False
        if folder.exists():
            folder.rmdir()
    except OSError:
        return False
    run(["xdg-user-dirs-update", "--set", "DESKTOP", str(home)])
    return True


@lru_cache(maxsize=16)
def _installed(package, status, _changed):
    data = b"\n" + Path(status).read_bytes()
    start = data.find(b"\nPackage: " + package.encode() + b"\n")
    if start < 0:
        return ""
    end = data.find(b"\n\n", start + 1)
    entry = data[start:end if end > 0 else len(data)].decode("utf-8", "replace")
    version = re.search(r"^Version: (?:\d+:)?(\S+)", entry, re.M)
    return version[1] if version and re.search(r"^Status: .* installed$", entry, re.M) else ""


def installed(package, status="/var/lib/dpkg/status"):
    """The version of an installed Debian package, without its epoch, or "". The list is several
    megabytes, so it is read again only once dpkg has changed it."""
    try:
        return _installed(package, status, os.stat(status).st_mtime_ns)
    except OSError:
        return ""


def memory_snapshot(path=Path("/proc/self/status")):
    """Linux reports resident and peak resident memory in KiB."""
    values = {}
    try:
        for line in path.read_text().splitlines():
            key, _, content = line.partition(":")
            if key in ("VmRSS", "VmHWM"):
                number, unit = content.split()
                if unit == "kB" and number.isdecimal():
                    values[key] = int(number) * 1024
    except (OSError, ValueError):
        return {}
    return values


def security_status(stamp, reboot, live, now=None):
    """What Settings → System says about Debian's automatic security updates (unattended-upgrades),
    as (text, fields) parts for translation. stamp: the file apt touches after each run;
    reboot: /run/reboot-required; live: running from USB."""
    import time
    if live:
        return [("Sker på en installerad dator, inte i livesystemet", {})]
    parts = [("Automatiska", {})]
    try:
        days = int(((now or time.time()) - Path(stamp).stat().st_mtime) // 86400)
    except OSError:
        parts.append(("inte körda än", {}))
    else:
        parts.append(("i dag", {}) if days <= 0 else ("i går", {}) if days == 1 else ("för {n} dagar sedan", {"n": days}))
    if Path(reboot).exists():
        parts.append(("starta om för att slutföra", {}))
    return parts


def crumb_parts(folder, home, keep=4):
    """Breadcrumbs for a folder: (name, path) from Home ("Hem") or from /, the last `keep`
    parts with a (…, None) in front when parts were left out."""
    folder, home = Path(folder), Path(home)
    if folder == home or home in folder.parents:
        parts = [("Hem", home)]
        for name in folder.relative_to(home).parts:
            parts.append((name, parts[-1][1] / name))
    else:
        parts = [("/", Path("/"))]
        for name in folder.parts[1:]:
            parts.append((name, parts[-1][1] / name))
    if len(parts) > keep + 1:
        parts = [parts[0], ("…", None), *parts[-keep + 1:]]
    return parts


def address_target(current, value):
    """Treat the entry as a path, never a command. Spaces are part of names."""
    if not value:
        raise ValueError("Ange en sökväg.")
    try:
        return current / Path(value).expanduser()
    except RuntimeError as err:
        raise ValueError("Hemmappen kunde inte hittas.") from err


def rename_new(source, dest):
    """Atomic no-replace on Linux, including for directories and dangling links."""
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    rename = libc.renameat2
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(source), -100, os.fsencode(dest), 1):
        err = ctypes.get_errno()
        if err not in (errno.EINVAL, errno.ENOSYS):
            raise OSError(err, os.strerror(err), str(dest))
        # Some file systems (older FAT drivers, some FUSE disks) lack no-replace renames.
        if os.path.lexists(dest):
            raise FileExistsError(errno.EEXIST, os.strerror(errno.EEXIST), str(dest))
        os.rename(source, dest)


COPY, MOVE, TRASH = "copy", "move", "trash"


def drop_action(paths, place, copy=False, move=False, kept=()):
    """What files dropped on a folder (or TRASH) would do: COPY, MOVE, TRASH or None, nothing. paths is None
    for another program's files, which are not known before they are dropped. kept: folders everyone has
    (Dokument, Bilder …): they are copied, never moved by a hand that slipped."""
    fixed = bool(paths) and any(path in kept for path in paths)
    if place == TRASH:
        return TRASH if paths and not fixed else None
    place = place.resolve()
    if not os.access(place, os.W_OK | os.X_OK):
        return None
    if paths is None:
        return COPY
    if any(path.parent == place or place.is_relative_to(path) for path in paths):
        return None  # Already there, or a folder in itself.
    if copy or fixed:
        return COPY
    if move:
        return MOVE
    try:
        here = place.stat().st_dev
        return MOVE if all(path.lstat().st_dev == here for path in paths) else COPY
    except OSError:
        return None


def move_across(src, meta, dest):
    """Move to another disk: a complete copy appears under its name, then the original goes."""
    import shutil
    import stat
    with tempfile.TemporaryDirectory(prefix=".klart-", dir=dest.parent) as work:
        candidate = Path(work) / "copy"
        if stat.S_ISDIR(meta.st_mode):
            shutil.copytree(src, candidate, symlinks=True)
        else:
            shutil.copy2(src, candidate, follow_symlinks=False)
        rename_new(candidate, dest)
    if stat.S_ISDIR(meta.st_mode):
        shutil.rmtree(src)
    else:
        src.unlink()


def transfer(sources, directory, move=False):
    """Check all names before changing anything. Publish each item only when complete."""
    import shutil
    import stat
    directory = directory.resolve(strict=True)
    device = directory.stat().st_dev
    plan = {}
    for src in sources:
        meta = src.lstat()
        if not (stat.S_ISDIR(meta.st_mode) or stat.S_ISLNK(meta.st_mode) or stat.S_ISREG(meta.st_mode)):
            raise ValueError(T("Kan inte överföra specialfilen {name}", name=src.name))
        if stat.S_ISDIR(meta.st_mode) and directory.is_relative_to(src.resolve(strict=True)):
            raise ValueError("En mapp kan inte placeras i sig själv.")
        dest = child(directory, src.name)
        if dest in plan:
            raise FileExistsError("Flera objekt har samma namn.")
        plan[dest] = (src, meta)
    completed = []
    try:
        for dest, (src, meta) in plan.items():
            current = src.lstat()
            if not os.path.samestat(current, meta):
                raise OSError(T("{name} har ändrats. Markera på nytt.", name=src.name))
            if move and current.st_dev == device:
                rename_new(src, dest)
            elif move:
                move_across(src, current, dest)
            else:
                with tempfile.TemporaryDirectory(prefix=".klart-", dir=directory) as work:
                    candidate = Path(work) / "copy"
                    if stat.S_ISDIR(meta.st_mode):
                        shutil.copytree(src, candidate, symlinks=True)
                    else:
                        shutil.copy2(src, candidate, follow_symlinks=False)
                    rename_new(candidate, dest)
            completed.append(dest)
    except OSError as err:
        if completed:
            raise OSError(T("{done} av {total} slutförda. {err}", done=len(completed), total=len(plan), err=err)) from err
        raise
    return completed
