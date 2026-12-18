"""Minimal HTTP-klient på standardbiblioteket, bakom ett utbytbart protokoll."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

from .. import __version__

Progress = Callable[[int, int | None], None]


class HttpError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class HttpClient(Protocol):
    def get_json(self, url: str, headers: dict[str, str] | None = None) -> Any: ...

    def get_text(self, url: str, headers: dict[str, str] | None = None) -> str: ...

    def download(self, url: str, dest: Path, progress: Progress | None = None) -> None: ...


class UrllibClient:
    def __init__(self, timeout: float = 15.0) -> None:
        self.timeout = timeout

    def _open(self, url: str, headers: dict[str, str] | None):
        req = urllib.request.Request(url, headers={"User-Agent": f"emu/{__version__}",
                                                   **(headers or {})})
        try:
            return urllib.request.urlopen(req, timeout=self.timeout)  # noqa: S310
        except urllib.error.HTTPError as exc:
            raise HttpError(f"HTTP {exc.code} för {url}", exc.code) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise HttpError(f"Nätverksfel för {url}: {exc}") from exc

    def get_text(self, url: str, headers: dict[str, str] | None = None) -> str:
        with self._open(url, headers) as resp:
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace")

    def get_json(self, url: str, headers: dict[str, str] | None = None) -> Any:
        try:
            return json.loads(self.get_text(url, headers))
        except ValueError as exc:
            raise HttpError(f"Ogiltig JSON från {url}") from exc

    def download(self, url: str, dest: Path, progress: Progress | None = None) -> None:
        with self._open(url, None) as resp, dest.open("wb") as out:
            total = resp.headers.get("Content-Length")
            total_i = int(total) if total and total.isdigit() else None
            done = 0
            while chunk := resp.read(64 * 1024):
                out.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total_i)
