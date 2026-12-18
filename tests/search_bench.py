"""Compare the file part of Super + Space before and after the name index.

Whitepaper chapter 8: five warm-ups, 30 measurements, median and 95th percentile,
a folder with 10 000 files. Run with an ephemeral directory only.
"""
from pathlib import Path
from statistics import median
import runpy
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import findex  # noqa: E402
K = runpy.run_path(str(ROOT / "live/config/includes.chroot/usr/local/bin/klart"))


def measure(work):
    for _ in range(5):
        work()
    times = []
    for _ in range(30):
        start = time.perf_counter()
        result = work()
        times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return median(times), times[int(len(times) * .95) - 1], len(result)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for n in range(10000):
            folder = home / f"Projekt {n % 20}" / f"del {n % 7}"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"fil {n} åäö.txt").touch()
        env = {"XDG_CACHE_HOME": str(home / ".cache")}
        start = time.perf_counter()
        files, dirs = findex.scan(findex.roots([], home))
        findex.write(findex.index_path(home, env), files)
        built = (time.perf_counter() - start) * 1000
        rows = [("before: walk on each search", lambda: dict(K["file_entries"](home))),
                ("after: read name index", lambda: K["file_choices"](home, {"index_files": True}, env))]
        print(f"BENCH index build {len(files)} names in {len(dirs)} folders: {built:.0f} ms")
        for name, work in rows:
            med, p95, count = measure(work)
            print(f"BENCH {name}: median {med:.1f} ms, P95 {p95:.1f} ms, {count} selectable files")


if __name__ == "__main__":
    main()
