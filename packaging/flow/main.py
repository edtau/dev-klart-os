"""KLART Flow command line and desktop launcher."""

import argparse
import os
import resource
import sys
import time
import wave
from pathlib import Path
from dataclasses import replace

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from core import MODES, RATE, Mixer, Player, preset, render  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="KLART Flow · lokal musikgenerator")
    task = parser.add_mutually_exclusive_group()
    task.add_argument("--wav", type=Path, help="skapa en ny WAV-fil utan att starta fönstret")
    task.add_argument("--test", action="store_true", help="mät ljudmotorns hastighet utan uppspelning")
    task.add_argument("--play", action="store_true", help="spela från terminalen utan fönster")
    parser.add_argument("--mode", choices=["fokus", "driv", "balans", "skapa", "vila"], default="fokus")
    parser.add_argument("--seed", type=int, choices=None, help="heltal 1–4294967295")
    parser.add_argument("--seconds", type=int, default=60, help="längd för terminalkommandon, 1–14400 sekunder")
    parser.add_argument("--bpm", type=int, help="tempo, 55–150")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 14400:
        parser.error("Välj 1–14400 sekunder.")
    if args.seed is not None and not 1 <= args.seed <= 4294967295:
        parser.error("Ogiltigt startvärde")
    mix = preset([x.casefold() for x in MODES].index(args.mode), args.seed)
    if args.bpm is not None:
        if not 55 <= args.bpm <= 150:
            parser.error("Ogiltigt tempo")
        mix = replace(mix, tempo=args.bpm)
    if args.test or args.wav or args.play:
        print(f"{MODES[mix.mode]} · {mix.tempo} BPM · startvärde {mix.seed}")
    if args.test:
        t = time.perf_counter()
        cpu = time.process_time()
        render(mix, args.seconds)
        wall = time.perf_counter() - t
        used = time.process_time() - cpu
        print(f"{args.seconds} s ljud på {wall:.3f} s · {args.seconds / wall:.1f} gånger realtid")
        print(f"CPU-tid {used:.3f} s · {used / args.seconds:.2%} av en kärna vid realtid")
        print(f"Max RAM för testprocessen {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.1f} MiB")
    elif args.wav:
        try:
            with args.wav.open("xb") as f:
                with wave.open(f, "wb") as w:
                    w.setparams((2, 2, RATE, 0, "NONE", ""))
                    e = Mixer(mix)
                    end = RATE * args.seconds
                    while e.frames < end:
                        w.writeframesraw(e.block(mix, end=end))
        except OSError as exc:
            sys.exit(str(exc))
    elif args.play:
        player = Player(mix)
        player.limit = args.seconds
        player.playing = True
        try:
            while player.playing:
                time.sleep(0.1)
            time.sleep(0.17)
            if player.error:
                sys.exit(player.error)
        except KeyboardInterrupt:
            pass
        finally:
            player.close()
    else:
        if not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY") or os.getenv("QT_QPA_PLATFORM")):
            sys.exit("Ingen grafisk session. Använd --play, --wav eller --test.")
        import gui

        return gui.main()


if __name__ == "__main__":
    sys.exit(main())
