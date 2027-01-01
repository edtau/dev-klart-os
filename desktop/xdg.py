"""Where KLART keeps a person's files: the XDG base directories, read the way the specification
says. An empty or relative value is ignored and the usual folder in home is used, so every part of
the desktop finds the same file. No GTK here: the command-line tools use it too.
"""
import os
from pathlib import Path

DEFAULTS = {"XDG_CONFIG_HOME": ".config", "XDG_CACHE_HOME": ".cache",
            "XDG_DATA_HOME": ".local/share", "XDG_STATE_HOME": ".local/state"}


def base(name, env=None, home=None):
    value = (os.environ if env is None else env).get(name, "")
    if value.startswith("/"):
        return Path(value)
    return Path(Path.home() if home is None else home) / DEFAULTS[name]


def config(env=None, home=None):
    return base("XDG_CONFIG_HOME", env, home)


def cache(env=None, home=None):
    return base("XDG_CACHE_HOME", env, home)


def data(env=None, home=None):
    return base("XDG_DATA_HOME", env, home)


def state(env=None, home=None):
    return base("XDG_STATE_HOME", env, home)


def preferences(env=None, home=None):
    """The desktop's settings file, which Inställningar writes."""
    return config(env, home) / "klart/preferences.json"


def another_home(home, env=os.environ):
    """The same session with another home, and everything a program keeps for itself in it (selftestapp.py)."""
    return {**env, "HOME": str(home), **{name: str(home / folder) for name, folder in DEFAULTS.items()}}
