from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class RemoteFile:
    name: str
    url: str
    size: int | None = None


@dataclass(frozen=True)
class RemoteItem:
    provider: str
    id: str
    title: str
    description: str = ""
    system_id: str | None = None
    page_url: str = ""
    license: str = ""
    popularity: int = 0
    # Filer som redan är kända vid sökningen (Aminet); annars hämtas de via files().
    files: tuple[RemoteFile, ...] = field(default=())


class SearchProvider(Protocol):
    id: str
    name: str

    def supports(self, system_id: str | None) -> bool: ...

    def search(self, query: str, system_id: str | None = None) -> list[RemoteItem]: ...

    def files(self, item: RemoteItem) -> list[RemoteFile]: ...
