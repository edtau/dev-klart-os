"""Sparar nedladdningar direkt i rätt systemmapp i biblioteket."""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..core import systems
from .http import HttpClient, Progress
from .models import RemoteFile, RemoteItem

_UNSAFE = re.compile(r"[^\w.\-+()\[\] ]")


def safe_filename(name: str) -> str:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]
    base = _UNSAFE.sub("_", base).strip(" .")
    if not base:
        raise ValueError(f"Ogiltigt filnamn: {name!r}")
    return base


class Downloader:
    def __init__(self, http: HttpClient, root: Path) -> None:
        self._http = http
        self._root = Path(root)

    @property
    def root(self) -> Path:
        return self._root

    def target(self, item: RemoteItem, file: RemoteFile) -> Path:
        # En unik filändelse (.gbc, .adf …) avgör mappen, annars källans gissning.
        ext = "." + file.name.rsplit(".", 1)[-1].lower() if "." in file.name else ""
        by_ext = systems.by_unique_extension(ext)
        folder = by_ext.id if by_ext else (item.system_id or "inkorg")
        return self._root / folder / safe_filename(file.name)

    def download(self, item: RemoteItem, file: RemoteFile,
                 progress: Progress | None = None) -> Path:
        dest = self.target(item, file)
        if dest.exists():
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        try:
            self._http.download(file.url, part, progress)
            part.replace(dest)
        finally:
            part.unlink(missing_ok=True)
        dest.with_name(dest.name + ".source.json").write_text(json.dumps({
            "provider": item.provider, "id": item.id, "title": item.title,
            "url": file.url, "page": item.page_url, "license": item.license,
        }, ensure_ascii=False, indent=1))
        return dest
