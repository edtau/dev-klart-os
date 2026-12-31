"""What it is like to go between programs when they do not all fit in the memory.

Run as the first process of a small Debian 13 in QEMU (.github/workflows/memory-probe.yml), with
4 GB of memory and the 2 GB swap file KLART's installer makes. Eleven programs have built a heap of
ordinary objects of about 430 MB each. Then one after the other is brought forward and needs 60 MB
of what it has: mostly the same part, sometimes another. The time until it has it is what is measured.

  python3 memory_probe.py file|zswap|zram
"""
import os
from pathlib import Path
import random
import subprocess
import sys
import time

PROGRAMS, PARTS, PART = 11, 7, 60  # Programs, parts in each, and a part's size in MB.
SECONDS = 150


def run(*command):
    subprocess.run(command, check=True)


def write(place, value):
    Path(place).write_text(str(value))


def prepare(way):
    if way == "zswap":
        run("systemd-tmpfiles", "--create", "/klart-minne.conf")  # KLART's own, as at start.
    if way == "zram":
        run("modprobe", "zram")
        write("/sys/block/zram0/comp_algorithm", "lz4")
        write("/sys/block/zram0/disksize", "2G")
        run("mkswap", "-q", "/dev/zram0")
        run("swapon", "-p", "100", "/dev/zram0")
        write("/proc/sys/vm/page-cluster", 0)  # Nothing is won by reading ahead from memory.
    run("fallocate", "-l", "2G", "/swapfile")  # As desktop/installer.py makes it.
    run("chmod", "600", "/swapfile")
    run("mkswap", "-q", "/swapfile")
    run("swapon", "/swapfile")
    for name in ("enabled", "compressor", "zpool", "max_pool_percent", "shrinker_enabled"):
        place = Path("/sys/module/zswap/parameters", name)
        print("ZSWAP", name, place.read_text().strip() if place.exists() else "-", flush=True)


def resident():
    return int(Path("/proc/self/statm").read_text().split()[1]) * 4096 / 1e6


def program(number, orders, answers):
    """Builds its heap from Python's own source code, and then touches the part it is told to."""
    rng = random.Random(number)
    lines = [line for file in sorted(Path("/usr/lib/python3.13").glob("*.py"))
             for line in file.read_text(errors="replace").splitlines()]
    parts = []
    for _ in range(PARTS):
        part, start = [], resident()
        while resident() - start < PART:
            part.extend((number, len(line), line.split()) for line in rng.choices(lines, k=2000))
        parts.append(part)
    os.write(answers, b"k")
    while True:
        order = os.read(orders, 1)
        if not order:
            return
        sum(len(word) for _n, _l, words in parts[order[0]] for word in words)
        os.write(answers, b"k")


def main():
    way = sys.argv[1]
    prepare(way)
    children = []
    began = time.monotonic()
    for number in range(PROGRAMS):
        (hear, order), (answer, done) = os.pipe(), os.pipe()
        if not os.fork():
            os.close(order)
            for _pid, other, _answer in children:
                os.close(other)
            program(number, hear, done)
            os._exit(0)
        os.close(hear)
        os.close(done)
        children.append((number, order, answer))
        assert os.read(answer, 1) == b"k", f"program {number} was stopped: the memory is out"
    print(f"BUILT {time.monotonic() - began:.0f} s", flush=True)
    rng, times = random.Random(1), []
    end = time.monotonic() + SECONDS
    while time.monotonic() < end:
        _number, order, answer = rng.choice(children)
        part = 0 if rng.random() < .7 else rng.randrange(1, PARTS)
        start = time.monotonic()
        os.write(order, bytes([part]))
        assert os.read(answer, 1) == b"k", "a program was stopped: the memory is out"
        times.append(time.monotonic() - start)
    times.sort()

    def at(share):
        return times[min(len(times) - 1, int(share * len(times)))] * 1000
    print(f"METRIC {way}: {len(times)} changes, median {at(.5):.0f} ms, one in ten over {at(.9):.0f} ms, "
          f"worst {times[-1] * 1000:.0f} ms", flush=True)
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.split(":")[0] in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree", "Zswap", "Zswapped"):
            print("MEMORY", line, flush=True)
    for name in ("pswpin", "pswpout", "zswpin", "zswpout", "zswpwb"):
        print("PAGES", next((line for line in Path("/proc/vmstat").read_text().splitlines()
                             if line.startswith(name + " ")), name + " -"), flush=True)
    if way == "zram":
        print("ZRAM", Path("/sys/block/zram0/mm_stat").read_text().strip(), flush=True)


main()
