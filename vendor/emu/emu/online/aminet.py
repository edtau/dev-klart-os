"""Aminet – världens största arkiv med fritt distribuerbar Amiga-mjukvara.

Sökresultatet är en HTML-tabell med kolumnerna
name, version, path, dls, size, date, arch, desc. Parsern letar efter
mönster (sökväg som ``game/shoot``, datum, storlek) i stället för fasta
kolumnindex, så den tål mindre layoutändringar.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import quote

from .http import HttpClient
from .models import RemoteFile, RemoteItem

BASE = "https://aminet.net"
_PATH = re.compile(r"^[a-z]+/[a-z0-9]+$")
_FILE = re.compile(r"^[\w.\-+]+\.(lha|lzh|lzx|zip|adf|dms|tar\.gz|tgz)$", re.IGNORECASE)
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SIZE = re.compile(r"^\d+(\.\d+)?[KMG]$")
_ARCH = re.compile(r"^(m68k|ppc|i386|x86_64|generic)[\w\-]*$")
_SIZE_MULT = {"K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}


class _Rows(HTMLParser):
    """Samlar varje <tr> som en lista av celltexter (inklusive img-alt)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag == "img" and self._cell is not None:
            alt = dict(attrs).get("alt") or dict(attrs).get("title")
            if alt:
                self._cell.append(alt)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._row is not None and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def _size(text: str) -> int | None:
    m = _SIZE.match(text)
    if not m:
        return None
    return int(float(text[:-1]) * _SIZE_MULT[text[-1]])


def parse_results(html: str) -> list[dict]:
    parser = _Rows()
    parser.feed(html)
    results = []
    for cells in parser.rows:
        path_i = next((i for i, c in enumerate(cells) if _PATH.match(c)), None)
        name_i = next((i for i, c in enumerate(cells) if _FILE.match(c)), None)
        if path_i is None or name_i is None or name_i > path_i:
            continue
        rest = cells[path_i + 1:]
        date = next((c for c in rest if _DATE.match(c)), "")
        size = next((_size(c) for c in rest if _SIZE.match(c)), None)
        arch = next((c for c in rest if _ARCH.match(c)), "")
        tail = rest[rest.index(arch) + 1:] if arch else (rest[rest.index(date) + 1:] if date else [])
        desc = next((c for c in tail if c and c not in ("-", "(readme)")), "")
        version = cells[name_i + 1] if path_i - name_i == 2 else ""
        results.append({"name": cells[name_i], "version": version, "path": cells[path_i],
                        "date": date, "size": size, "arch": arch, "desc": desc})
    return results


class AminetProvider:
    id = "aminet"
    name = "Aminet"

    def __init__(self, http: HttpClient, base: str = BASE,
                 sections: tuple[str, ...] = ("game/", "demo/")) -> None:
        self._http = http
        self._base = base.rstrip("/")
        self._sections = sections

    def supports(self, system_id: str | None) -> bool:
        return system_id in (None, "amiga")

    def search(self, query: str, system_id: str | None = None) -> list[RemoteItem]:
        if not self.supports(system_id) or not query.strip():
            return []
        html = self._http.get_text(f"{self._base}/search?query={quote(query)}")
        items = []
        for r in parse_results(html):
            if not r["path"].startswith(self._sections):
                continue
            if r["arch"] and not r["arch"].startswith(("m68k", "generic")):
                continue  # PPC/x86-versioner går inte i en klassisk Amiga-emulator
            stem = r["name"].rsplit(".", 1)[0]
            file = RemoteFile(r["name"], f"{self._base}/{r['path']}/{r['name']}", r["size"])
            title = stem + (f" {r['version']}" if r["version"] else "")
            items.append(RemoteItem(
                provider=self.id, id=f"{r['path']}/{r['name']}", title=title,
                description=" · ".join(x for x in (r["desc"], r["path"], r["date"]) if x),
                system_id="amiga", page_url=f"{self._base}/package/{r['path']}/{stem}",
                license="Aminet (fritt distribuerbar)", files=(file,),
            ))
        return items

    def files(self, item: RemoteItem) -> list[RemoteFile]:
        return list(item.files)
