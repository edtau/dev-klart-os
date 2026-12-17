"""Measure identical synchronous GTK list updates in two separate processes."""
from pathlib import Path
from statistics import median
import os
import resource
import sys
import time
from unittest.mock import patch, Mock

assert os.geteuid() and os.environ.get("WLR_BACKENDS") == "headless"
sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "desktop"))
import ui

# Exclude directory I/O, typing debounce and rendering to a physical display.
with patch.object(ui.Folder, "load"):
    page = ui.Folder(Mock(), ui.HOME)
page.rows = [(f"Utkast-{n:04}.txt", "file", n, 1700000000) for n in range(2000)]
page.render()
assert len(page.store) == 2000
times = []
for repeat in range(6):
    start = time.perf_counter()
    for query, count in (("utkast-1", 1000), ("UTKAST-14", 100), ("tom", 0), ("", 2000)):
        page.search.set_text(query)
        page.search.emit("search-changed")
        assert len(page.store) == count
    times.append((time.perf_counter() - start) * 1000)
print("BENCH", sys.argv[2], "4 searches / 2000 files, median ms", round(median(times[1:]), 1),
      "peak process RSS KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
page.destroy()
