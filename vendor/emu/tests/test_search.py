from emu.core.search import search


def titles(games):
    return [g.title for g in games]


def test_ranking_prefix_then_word_then_fuzzy(game_factory):
    lib = [
        game_factory("Super Mario Bros", "nes", "/r/a.nes"),
        game_factory("Mario Kart 64", "n64", "/r/b.z64"),
        game_factory("Dr. Mario", "nes", "/r/c.nes"),
        game_factory("Lemmings", "amiga"),
    ]
    assert titles(search(lib, "mario")) == ["Mario Kart 64", "Dr. Mario", "Super Mario Bros"]


def test_typo_tolerant_subsequence(game_factory):
    lib = [game_factory("Lemmings"), game_factory("Turrican")]
    assert titles(search(lib, "lmmngs")) == ["Lemmings"]


def test_all_tokens_must_match_and_system_words_count(game_factory):
    lib = [
        game_factory("Turrican", "amiga"),
        game_factory("Turrican", "c64", "/r/t.d64"),
    ]
    res = search(lib, "turrican amiga")
    assert [g.system_id for g in res] == ["amiga"]
    assert search(lib, "zelda") == []


def test_tags_searchable(game_factory):
    lib = [game_factory("Banshee", tags=("AGA",)), game_factory("Xenon 2")]
    assert titles(search(lib, "aga")) == ["Banshee"]


def test_empty_query_sorted_and_system_filter_and_limit(game_factory):
    lib = [game_factory("b"), game_factory("A"), game_factory("c", "nes", "/r/c.nes")]
    assert titles(search(lib, "")) == ["A", "b", "c"]
    assert titles(search(lib, "", system_id="amiga")) == ["A", "b"]
    assert titles(search(lib, " ", limit=1)) == ["A"]


def test_fast_on_large_library(game_factory):
    import time
    lib = [game_factory(f"Game number {i}", "nes", f"/r/{i}.nes") for i in range(20000)]
    t = time.perf_counter()
    search(lib, "num 1999")
    assert time.perf_counter() - t < 1.0
