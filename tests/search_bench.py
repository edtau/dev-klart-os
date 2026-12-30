"""Sök with 10 000 files: making the name index, reading everything when the panel opens, and the time
from a letter to its answer. Whitepaper chapter 8: five warm-ups, 30 measurements, median and 95th
percentile. Run with an ephemeral directory only.
"""
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import entries  # noqa: E402
import findex  # noqa: E402
import matning  # noqa: E402
from search import Search  # noqa: E402


def main():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        for n in range(10000):
            folder = home / f"Projekt {n % 20}" / f"del {n % 7}"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"fil {n} åäö.txt").touch()
        index = home / ".cache/index"

        def whole():
            lines, dirs = findex.scan(findex.roots([], home))
            findex.write(index, lines)
            return lines, dirs
        med, p95, (lines, dirs) = matning.timed(whole)
        print(f"BENCH index build {findex.count(lines)} names in {len(dirs)} folders: median {med:.0f} ms, P95 {p95:.0f} ms")
        (dirs[-1] / "ny.txt").touch()

        def changed():
            lines, _new, _gone = findex.update(findex.lines_of(index), {dirs[-1]}, [home])
            findex.write(index, lines)
        med, p95, _none = matning.timed(changed)
        print(f"BENCH index after one new name: median {med:.0f} ms, P95 {p95:.0f} ms")
        med, p95, (items, files) = matning.timed(lambda: entries.gather(index, home, "sv"))
        print(f"BENCH Sök reads everything: median {med:.1f} ms, P95 {p95:.1f} ms, {len(items)} entries, {len(files)} files")
        letter = matning.typed(Search(items, files).find, ("fil 77", "terminal", "projekt 3 fil", "termnal"))
        print(f"BENCH Sök from a letter to its answer: median {letter:.1f} ms")


if __name__ == "__main__":
    main()
