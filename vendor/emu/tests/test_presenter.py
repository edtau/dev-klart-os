from emu.online.models import RemoteItem
from emu.ui.presenter import ALL, FAVORITES, LibraryPresenter, remote_rows

from .test_app import by_title, lib, service  # noqa: F401


def test_sidebar_counts(tmp_path, lib):  # noqa: F811
    svc, _ = service(tmp_path, lib)
    svc.toggle_favorite(by_title(svc, "Zork"))
    entries = LibraryPresenter(svc).sidebar()
    assert [(e.key, e.count) for e in entries][:3] == [(ALL, 4), (FAVORITES, 1), ("amiga", 2)]


def test_rows_follow_query_and_filter(tmp_path, lib):  # noqa: F811
    svc, _ = service(tmp_path, lib)
    p = LibraryPresenter(svc)
    p.filter = "amiga"
    assert {r.title for r in p.rows()} == {"Lemmings", "Turrican"}
    p.query = "turr"
    [row] = p.rows()
    assert row.system == "Commodore Amiga" and not row.favorite
    p.filter = FAVORITES
    assert p.rows() == []


def test_details_lists_emulators(tmp_path, lib):  # noqa: F811
    svc, _ = service(tmp_path, lib)
    p = LibraryPresenter(svc)
    assert "Amiberry, FS-UAE" in p.details(by_title(svc, "Lemmings"))
    svc2, _ = service(tmp_path / "b", lib, installed=())
    assert "ingen installerad" in LibraryPresenter(svc2).details(by_title(svc2, "Lemmings"))


def test_remote_rows():
    [row] = remote_rows([RemoteItem("github", "a/b", "B", "d", "nes", license="MIT",
                                    popularity=5)])
    assert row.system == "Nintendo NES" and row.source == "github · MIT · ★5"
