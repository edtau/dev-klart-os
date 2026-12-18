"""Kommandorad: `emu` startar TUI:t, underkommandon för skript och snabbstart."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from typing import TextIO

from .app import EmuService
from .core import emulators, systems


def _size(n: int | None) -> str:
    if not n:
        return ""
    for unit in ("B", "K", "M", "G"):
        if n < 1024:
            return f"{n:.0f}{unit}"
        n /= 1024
    return f"{n:.1f}T"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="emu", description="Spelstartare för emulatorer.")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("tui", help="Terminalgränssnitt (standard)")
    sub.add_parser("gtk", help="GTK4-gränssnitt")
    sub.add_parser("scan", help="Skanna om biblioteket")
    sub.add_parser("systems", help="Visa system i biblioteket")
    sub.add_parser("emulators", help="Visa installerade emulatorer och vad som saknas")

    ls = sub.add_parser("list", help="Lista/sök spel")
    ls.add_argument("query", nargs="*")
    ls.add_argument("-s", "--system")
    ls.add_argument("--fav", action="store_true", help="Bara favoriter")

    play = sub.add_parser("play", help="Starta bästa träffen")
    play.add_argument("query", nargs="+")
    play.add_argument("-s", "--system")
    play.add_argument("-e", "--emulator")
    play.add_argument("-n", "--dry-run", action="store_true", help="Visa bara kommandot")

    on = sub.add_parser("online", help="Sök spel på nätet (Aminet, GitHub-homebrew)")
    on.add_argument("query", nargs="+")
    on.add_argument("-s", "--system")
    on.add_argument("-p", "--provider", action="append")
    on.add_argument("--get", type=int, metavar="N", help="Ladda ner träff nummer N")
    return p


def main(argv: Sequence[str] | None = None,
         service_factory: Callable[[], EmuService] = EmuService.create,
         out: TextIO = sys.stdout) -> int:
    args = build_parser().parse_args(argv)
    cmd = args.cmd or "tui"

    if cmd in ("tui", "gtk"):
        try:
            if cmd == "tui":
                from .ui.tui import run
            else:
                from .ui.gtk import run
        except ImportError as exc:
            extra = "tui" if cmd == "tui" else "gtk"
            print(f"Gränssnittet kräver extra paket ({exc.name}). "
                  f"Installera med: pip install 'emu[{extra}]'", file=out)
            return 2
        return run(service_factory())

    svc = service_factory()
    system = getattr(args, "system", None)
    if system:
        found = systems.find(system)
        if not found:
            print(f"Okänt system: {system}", file=out)
            return 2
        system = found.id

    if cmd == "scan":
        games = svc.rescan()
        print(f"{len(games)} spel i {len(svc.systems_in_library())} system.", file=out)
    elif cmd == "systems":
        for sid, name, n in svc.systems_in_library():
            print(f"{sid:<12} {name:<32} {n:>5}", file=out)
    elif cmd == "list":
        for g in svc.find(" ".join(args.query), system, favorites_only=args.fav):
            star = "★" if g.id in svc.state.favorites else " "
            disks = f" [{len(g.paths)} diskar]" if g.is_multi_disk else ""
            print(f"{star} {g.title}{disks}  ({systems.get(g.system_id).name})", file=out)
    elif cmd == "play":
        hits = svc.find(" ".join(args.query), system, limit=1)
        if not hits:
            print("Inget spel matchade.", file=out)
            return 1
        game = hits[0]
        if args.dry_run:
            cmd_line = svc.command_for(game, args.emulator)
            if cmd_line is None:
                print("Ingen emulator kan köra spelet.", file=out)
                return 1
            print(" ".join(cmd_line), file=out)
            return 0
        res = svc.launch(game, args.emulator)
        print(res.message, file=out)
        return 0 if res.ok else 1
    elif cmd == "emulators":
        _print_emulators(svc, out)
    elif cmd == "online":
        return _online(svc, args, system, out)
    return 0


def _print_emulators(svc: EmuService, out: TextIO) -> None:
    installed = svc.installed_emulators()
    print("Installerade:", file=out)
    for e in installed:
        extra = f"  kärnor: {', '.join(sorted(e.cores))}" if e.cores else ""
        print(f"  ✓ {e.spec.name:<22} {' '.join(e.command)}{extra}", file=out)
    have = {sid for e in installed for sid in (e.cores or e.spec.systems)}
    missing = [(sid, name) for sid, name, _ in svc.systems_in_library() if sid not in have]
    if missing:
        print("\nSystem i biblioteket utan emulator:", file=out)
        for sid, name in missing:
            options = [e for e in emulators.for_system(sid) if not e.cores]
            hint = ", ".join(f"{e.name}" + (f" (flatpak {e.flatpak})" if e.flatpak else "")
                             for e in options[:3]) or "RetroArch + kärna"
            print(f"  ✗ {name}: {hint}", file=out)


def _online(svc: EmuService, args, system: str | None, out: TextIO) -> int:
    res = svc.online_search(" ".join(args.query), system, args.provider)
    for pid, err in res.errors.items():
        print(f"! {pid}: {err}", file=out)
    if not res.items:
        print("Inga träffar.", file=out)
        return 1
    if args.get is None:
        for i, item in enumerate(res.items, 1):
            sys_name = systems.get(item.system_id).name if item.system_id else "?"
            lic = f" [{item.license}]" if item.license else ""
            print(f"{i:>3}. {item.title} – {sys_name} ({item.provider}){lic}", file=out)
            if item.description:
                print(f"     {item.description[:100]}", file=out)
        print("\nLadda ner med --get N", file=out)
        return 0
    if not 1 <= args.get <= len(res.items):
        print("Ogiltigt nummer.", file=out)
        return 2
    item = res.items[args.get - 1]
    files = svc.online_files(item)
    if not files:
        print(f"Inga nedladdningsbara spelfiler hittades. Se {item.page_url}", file=out)
        return 1
    for f in files:
        path = svc.download(item, f)
        print(f"Sparad: {path} {_size(f.size)}", file=out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
