"""Wallpapers: the ones KLART ships and safe copies of the user's own picks. No GTK.

The packs follow the day: one place in four lights, changed by the clock (daylight.phase). Every
colour theme has a pack of its own, so "tema" as the choice means the one that goes with the theme.

A picked picture is copied into ~/.local/share/klart/bakgrund, so moving or
deleting the original does not change the desktop. Only the current copy is kept.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from lang import T
import xdg

BUILTIN = (("Gryning", "gryning.png"), ("Kväll", "kvall.jpg"), ("Natt", "natt.jpg"), ("Fjäll", "fjall.jpg"))
TYPES = (".png", ".jpg", ".jpeg", ".webp")
LIMIT = 64 * 2**20
PREFIX = "bakgrund-"
# (key, name, the colour theme it is made for), in the order Inställningar lists the themes
# (palette.PALETTES). Drawn by scripts/make-wallpaper-packs into desktop/bakgrunder.
PACKS = (("sjo", "Sjö", ""), ("skiffer", "Skiffer", "grafit"), ("moln", "Moln", "pastell"),
         ("skargard", "Skärgård", "skymning"), ("skog", "Skog", "skog"), ("norrsken", "Norrsken", "nordljus"),
         ("dimma", "Dimma", "lugn"), ("vass", "Vass", "dampat"), ("ang", "Äng", "ljusning"),
         ("glaciar", "Glaciär", "pigg"), ("horisont", "Horisont", "fokus"), ("dyner", "Dyner", "ogonvila"),
         ("glod", "Glöd", "kvallsvila"), ("raster", "Raster", "c64"), ("koppar", "Koppar", "amiga"))
THEMED = "tema"  # The choice that follows the colour theme.
PACK_CHOICES = ("", THEMED, *(key for key, _name, _theme in PACKS))
PHASES = ("gryning", "dag", "kvall", "natt")  # As in the file names; daylight.phase says which it is.
_COLOURS = {}


def folder(home, env=os.environ):
    return xdg.data(env, home) / "klart/bakgrund"


def builtin(here):
    return [(title, Path(here) / name) for title, name in BUILTIN if (Path(here) / name).is_file()]


def pack_for(theme):
    """The pack made for a colour theme; KLART's own for a theme without one."""
    return next((key for key, _name, made_for in PACKS if made_for == theme), PACKS[0][0])


def pack_in_use(pack, theme):
    """The pack a choice means now, or "" for a picture that is the same all day."""
    return pack_for(theme) if pack == THEMED else pack


def picture(here, pack, theme, phase):
    """The pack's picture for this time of the day, or None: no pack chosen, or a missing file."""
    path = Path(here) / "bakgrunder" / f"{pack_in_use(pack, theme)}-{phase}.webp"
    return path if pack and path.is_file() else None


def card(here, pack):
    """The small picture of a pack: its four lights side by side."""
    return Path(here) / "bakgrunder" / f"{pack}.webp"


def colours(path):
    """[average, darkest, lightest] of a pack's picture, written when it was drawn, so that no
    window has to decode it to know them. None for every other picture."""
    path = Path(path)
    if path.parent.name != "bakgrunder":
        return None
    if path.parent not in _COLOURS:
        try:
            _COLOURS[path.parent] = json.loads((path.parent / "farger.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _COLOURS[path.parent] = {}
    return _COLOURS[path.parent].get(path.name)


def remembered(file, key):
    """The colours remember() wrote for this very picture (its path and when it was written), or None."""
    try:
        found = json.loads(Path(file).read_text(encoding="utf-8"))
        same, colours = found["picture"] == list(key), found["colours"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    right = isinstance(colours, list) and len(colours) == 3 and all(
        isinstance(c, str) and re.fullmatch(r"#[0-9a-f]{6}", c) for c in colours)
    return tuple(colours) if same and right else None


def remember(file, key, colours):
    """For the next program that starts. Only the latest picture: the one before is not asked for."""
    try:
        from model import write_atomic
        Path(file).parent.mkdir(parents=True, exist_ok=True)
        write_atomic(file, json.dumps({"picture": list(key), "colours": list(colours)}))
    except OSError:
        pass  # Then the next program reads the picture itself.


def usable(path):
    path = Path(path)
    return path.suffix.lower() in TYPES and path.is_file()


def kept(path, home, here, env=os.environ):
    """Already in a place that KLART controls, so no copy is needed."""
    path = Path(path).resolve()
    return path.parent in (Path(here).resolve(), folder(home, env).resolve())


def adopt(source, home, here, check=lambda path: None, env=os.environ):
    """Return the path to store in the preferences. check(path) raises if the picture cannot be shown."""
    source = Path(source)
    if source.suffix.lower() not in TYPES:
        raise ValueError("Bakgrunden kan vara PNG, JPEG eller WebP.")
    if not source.is_file():
        raise ValueError(T("{name} finns inte.", name=source.name))
    if source.stat().st_size > LIMIT:
        raise ValueError("Bilden är större än 64 MB.")
    if kept(source, home, here, env):
        check(source)
        return source
    digest = hashlib.sha256()
    with source.open("rb") as src:
        while chunk := src.read(1 << 20):
            digest.update(chunk)
    suffix = ".jpg" if source.suffix.lower() == ".jpeg" else source.suffix.lower()
    target = folder(home, env)
    target.mkdir(parents=True, exist_ok=True)
    dest = target / f"{PREFIX}{digest.hexdigest()[:16]}{suffix}"
    if dest.is_file():
        check(dest)
        return dest
    fd, tmp = tempfile.mkstemp(dir=target, prefix=".ny-", suffix=suffix)
    os.close(fd)
    try:
        shutil.copyfile(source, tmp)
        os.chmod(tmp, 0o644)
        check(Path(tmp))
        os.replace(tmp, dest)
    finally:
        Path(tmp).unlink(missing_ok=True)
    return dest


def tidy(home, keep=None, env=os.environ):
    """Remove copies that are no longer the wallpaper."""
    target = folder(home, env)
    if not target.is_dir():
        return
    for old in target.glob(PREFIX + "*"):
        if keep is None or old.resolve() != Path(keep).resolve():
            old.unlink(missing_ok=True)
