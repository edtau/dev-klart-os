"""Homebrew-spel från GitHub-releaser."""

from __future__ import annotations

import re
from urllib.parse import quote, urlencode

from ..core import systems
from .http import HttpClient, HttpError
from .models import RemoteFile, RemoteItem

API = "https://api.github.com"
_NOT_ROMS = {".exe", ".com", ".bat", ".conf", ".png", ".txt", ".md", ".pdf", ".dll", ".so",
             ".dmg", ".deb", ".rpm", ".appimage", ".apk", ".tar", ".gz", ".xz"}
_TOOLING = re.compile(r"emulator|dump|jailbreak|exploit|rom-?manager|frontend", re.IGNORECASE)
_SOURCE = re.compile(r"src|source|tools|sdk|linux|windows|win64|macos", re.IGNORECASE)


def _all_rom_extensions() -> set[str]:
    return {e for s in systems.SYSTEMS for e in s.extensions} - _NOT_ROMS


def guess_system(topics: list[str], text: str) -> str | None:
    words = set(topics) | set(re.findall(r"[a-z0-9\-]+", text.lower()))
    for sys_ in systems.SYSTEMS:
        if words & set(sys_.keywords):
            return sys_.id
    return None


class GitHubProvider:
    id = "github"
    name = "GitHub (homebrew)"

    def __init__(self, http: HttpClient, token: str | None = None, per_page: int = 30) -> None:
        self._http = http
        self._token = token
        self._per_page = per_page

    def _headers(self) -> dict[str, str]:
        h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    def supports(self, system_id: str | None) -> bool:
        return True

    def build_query(self, query: str, system_id: str | None) -> str:
        if system_id:
            sys_ = systems.get(system_id)
            kw = sys_.keywords[0] if sys_.keywords else sys_.id
            return f"{query} {kw} game".strip()
        return f"{query} homebrew game".strip()

    def search(self, query: str, system_id: str | None = None) -> list[RemoteItem]:
        params = urlencode({"q": self.build_query(query, system_id), "sort": "stars",
                            "order": "desc", "per_page": self._per_page})
        data = self._http.get_json(f"{API}/search/repositories?{params}", self._headers())
        items = []
        for repo in data.get("items", []):
            topics = repo.get("topics") or []
            desc = repo.get("description") or ""
            lic = (repo.get("license") or {}).get("spdx_id") or ""
            if _TOOLING.search(f"{' '.join(topics)} {desc}"):
                continue  # emulatorer, dumpverktyg m.m. är inga spel
            guessed = system_id or guess_system(topics, f"{repo['full_name']} {desc}")
            if guessed is None:
                continue
            items.append(RemoteItem(
                provider=self.id,
                id=repo["full_name"],
                title=repo["full_name"].split("/", 1)[1].replace("-", " ").replace("_", " "),
                description=desc,
                system_id=guessed,
                page_url=repo.get("html_url", ""),
                license="" if lic == "NOASSERTION" else lic,
                popularity=int(repo.get("stargazers_count") or 0),
            ))
        return items

    def files(self, item: RemoteItem) -> list[RemoteFile]:
        url = f"{API}/repos/{quote(item.id, safe='/')}/releases?per_page=10"
        try:
            releases = self._http.get_json(url, self._headers())
        except HttpError as exc:
            if exc.status == 404:
                return []
            raise
        allowed = _all_rom_extensions()
        for release in releases:  # nyaste först
            if release.get("draft"):
                continue
            files = [
                RemoteFile(a["name"], a["browser_download_url"], a.get("size"))
                for a in release.get("assets", [])
                if self._is_rom(a["name"], allowed)
            ]
            if files:
                return files
        return []

    @staticmethod
    def _is_rom(name: str, allowed: set[str]) -> bool:
        lower = name.lower()
        ext = "." + lower.rsplit(".", 1)[-1] if "." in lower else ""
        if ext not in allowed:
            return False
        return not (ext in (".zip", ".7z") and _SOURCE.search(lower))
