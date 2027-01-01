"""Measurements from whitepaper chapter 8, for CI and for a real computer. No GTK.

Search: time to read everything Super + Mellanslag can find, five warm-ups and 30 runs, and then
from a letter to its answer.
Idle: used memory (MemTotal - MemAvailable) and CPU over all cores during a quiet period.
Start: systemd-analyze, when available.
"""
from pathlib import Path
from statistics import median
import os
import subprocess
import time


def percentile(values, share):
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, round(share * len(ordered)) - 1))]


def timed(work, warmups=5, runs=30, clock=time.perf_counter):
    for _ in range(warmups):
        work()
    times = []
    for _ in range(runs):
        start = clock()
        result = work()
        times.append((clock() - start) * 1000)
    return median(times), percentile(times, .95), result


def typed(find, words=("budget", "terminal", "rapport 2", "instalningar"), clock=time.perf_counter):
    """Median ms from a letter to its answer, with words typed letter by letter."""
    times = []
    for word in words:
        for n in range(1, len(word) + 1):
            start = clock()
            find(word[:n])
            times.append((clock() - start) * 1000)
    return median(times)


def used_mib(meminfo):
    fields = {}
    for line in meminfo.splitlines():
        key, _, rest = line.partition(":")
        if rest.strip():
            fields[key] = int(rest.split()[0])
    return (fields["MemTotal"] - fields["MemAvailable"]) / 1024


def cpu_times(stat):
    """(busy, total) jiffies over all cores from the first line of /proc/stat."""
    numbers = [int(v) for v in stat.splitlines()[0].split()[1:]]
    idle = numbers[3] + (numbers[4] if len(numbers) > 4 else 0)
    total = sum(numbers[:8])
    return total - idle, total


def cpu_percent(before, after):
    busy = after[0] - before[0]
    total = after[1] - before[1]
    return 100 * busy / total if total > 0 else 0.0


def idle(seconds, read=lambda p: Path(p).read_text(), sleep=time.sleep):
    before = cpu_times(read("/proc/stat"))
    sleep(seconds)
    after = cpu_times(read("/proc/stat"))
    return used_mib(read("/proc/meminfo")), cpu_percent(before, after)


def work(proc=Path("/proc")):
    """{(process, its name): clock ticks it has used}"""
    found = {}
    for entry in proc.iterdir():
        if entry.name.isdigit():
            try:
                name, _, rest = (entry / "stat").read_text().partition("(")[2].rpartition(")")
                fields = rest.split()
                found[entry.name, name] = int(fields[11]) + int(fields[12])
            except (OSError, ValueError, IndexError):
                continue  # It ended while we looked.
    return found


def busiest(before, after):
    """The program that worked the most between two looks at work(), by its name, or None."""
    used = {}
    for key, ticks in after.items():
        used[key[1]] = used.get(key[1], 0) + ticks - before.get(key, 0)
    name = max(used, key=used.get, default=None)
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in name)[:24] if name and used[name] > 0 else None


def largest(proc=Path("/proc"), count=8, page=os.sysconf("SC_PAGE_SIZE")):
    """Resident memory per program name, largest first. statm is readable for every process.

    Shared libraries count once per process, so the sum is higher than used memory. The list
    shows where to look, not an exact split.
    """
    sizes = {}
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            name = (entry / "comm").read_text().strip()
            resident = int((entry / "statm").read_text().split()[1]) * page
        except (OSError, ValueError, IndexError):
            continue  # The process ended while we looked.
        if name and resident:
            name = "".join(c if c.isalnum() or c in "-_." else "_" for c in name)[:24]
            sizes[name] = sizes.get(name, 0) + resident
    ranked = sorted(sizes.items(), key=lambda item: (-item[1], item[0]))[:count]
    return [(name, size / 1048576) for name, size in ranked]


def startup(run=subprocess.run):
    try:
        out = run(["systemd-analyze", "time"], capture_output=True, text=True, timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return " ".join(out.split())


def search_report(search):
    """Search lines alone, saved before the idle period so an interrupted run still leaves them."""
    med, p95, (count, files), letter = search
    return "\n".join([
        f"METRIC sok_median_ms {med:.1f}",
        f"METRIC sok_p95_ms {p95:.1f}",
        f"METRIC sok_bokstav_ms {letter:.1f}",
        f"METRIC sok_traffar {count}",
        f"METRIC sok_filer {files}",
    ]) + "\n"


def report(search, memory, cpu, start, seconds, top=()):
    lines = search_report(search).splitlines() + [
        f"METRIC tomgang_minne_mib {memory:.0f}",
        f"METRIC tomgang_cpu_procent {cpu:.2f}",
        f"METRIC tomgang_sekunder {seconds}",
    ]
    if top:
        lines.append("METRIC minne_topp_mib " + " ".join(f"{name}={mib:.0f}" for name, mib in top))
    if start:
        lines.append("METRIC start " + start)
    return "\n".join(lines) + "\n"


def write(path, text):
    from model import write_atomic
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, text)
