"""Fortsätt: the projects you worked with last, and what was open in each. No GTK here.

Nothing is saved by hand. Sök remembers the files that were opened and when (search.Memory). Files
opened in the same project, near each other in time, are what you were doing. The desktop also notes
what was open together and where it stood (works.py). Typing "fortsätt" in Sök lists the projects, the
latest first, and Enter brings all of it back. Nowhere else is any of this seen.

A project is the folder with a sign of one (.git, pubspec.yaml), or else the folder a file is in. The
folders directly in home, such as Dokument and Hämtningar, are places and never projects.
"""
import os

SIGNS = (".git", "pubspec.yaml", "project.godot", "ProjectSettings/ProjectVersion.txt", "Cargo.toml", "package.json", "pyproject.toml", "CMakeLists.txt", "Makefile")
SITTING = 12 * 3600  # Opened this near the last one: the same sitting. A day's work, not a week's.
FILES = 5  # Opened again at the most. More windows than that is not where you were.
SHOWN = 8
WORDS = ("fortsatt", "continue")  # As search.fold leaves them.
ENOUGH = 5  # Letters of it. "fort" may be the beginning of a file's name.


class Project:
    __slots__ = ("folder", "files", "when", "code", "things")

    def __init__(self, folder, code):
        self.folder, self.code, self.files, self.when, self.things = folder, code, [], 0, []

    @property
    def name(self):
        return self.folder.rpartition("/")[2]


def place(path, home, exists=os.path.exists):
    """(the project's folder, whether it has a sign) for a file, or None."""
    home = str(home).rstrip("/")
    folder = path.rpartition("/")[0]
    if not folder.startswith(home + "/"):
        return None
    if folder[len(home) + 1:].split("/")[0] == "Anteckningar":
        return None  # Anteckningar opens on its last page by itself.
    up = folder
    while up.count("/") > home.count("/") + 1:
        if any(exists(f"{up}/{sign}") for sign in SIGNS):
            return up, True
        up = up.rpartition("/")[0]
    return (folder, False) if folder.count("/") > home.count("/") + 1 else None


def latest(opened, home, exists=os.path.exists):
    """The projects, the one worked with last first. opened: {path: (how often, when last)}."""
    found, places = {}, {}
    for path, (_count, when) in sorted(opened.items(), key=lambda one: -one[1][1]):
        if not path.startswith("/") or path.endswith("/") or not exists(path):
            continue
        folder = path.rpartition("/")[0]
        if folder not in places:
            places[folder] = place(path, home, exists)
        where = places[folder]
        if where is None:
            continue
        project = found.setdefault(where[0], Project(*where))
        project.when = project.when or when
        if project.when - when <= SITTING and len(project.files) < FILES:
            project.files.append(path)
    return list(found.values())[:SHOWN]


def asked(words):
    """The words after "fortsätt", when that is what the search begins with; None otherwise."""
    if words and len(words[0]) >= ENOUGH and any(word.startswith(words[0]) for word in WORDS):
        return words[1:]
    return None
