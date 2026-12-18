from pathlib import Path

from emu.core.library import LibraryScanner, clean_title

from .conftest import touch


def scan(root: Path):
    return {g.title: g for g in LibraryScanner([root]).scan()}


def test_clean_title_extracts_tags():
    assert clean_title("Alien_Breed_3D (AGA) [cr]") == ("Alien Breed 3D", ("AGA", "cr"))
    assert clean_title("Lemmings") == ("Lemmings", ())


def test_system_folders_and_extensions(tmp_path):
    touch(tmp_path / "amiga" / "Lemmings.adf")
    touch(tmp_path / "amiga" / "readme.txt")
    touch(tmp_path / "NES" / "Micro Mages (World).nes")
    touch(tmp_path / "megadrive" / "Tanglewood.bin")
    games = scan(tmp_path)
    assert set(games) == {"Lemmings", "Micro Mages", "Tanglewood"}
    assert games["Micro Mages"].system_id == "nes"
    assert games["Micro Mages"].tags == ("World",)
    assert games["Tanglewood"].system_id == "megadrive"


def test_ambiguous_extension_needs_system_folder(tmp_path):
    touch(tmp_path / "misc" / "game.bin")
    touch(tmp_path / "misc" / "turrican.adf")
    assert set(scan(tmp_path)) == {"turrican"}


def test_root_itself_can_be_a_system_folder(tmp_path):
    root = tmp_path / "amiga"
    touch(root / "Sub" / "Deep.adf")
    assert scan(root)["Deep"].system_id == "amiga"


def test_multi_disk_is_grouped_in_order(tmp_path):
    for n in (3, 1, 2):
        touch(tmp_path / "amiga" / f"Monkey Island (Disk {n} of 3).adf")
    touch(tmp_path / "amiga" / "Other_Disk1.adf")
    touch(tmp_path / "amiga" / "Other_Disk2.adf")
    games = scan(tmp_path)
    mi = games["Monkey Island"]
    assert [p.name for p in mi.paths] == [
        "Monkey Island (Disk 1 of 3).adf", "Monkey Island (Disk 2 of 3).adf",
        "Monkey Island (Disk 3 of 3).adf"]
    assert len(games["Other"].paths) == 2


def test_c64_sides_grouped(tmp_path):
    touch(tmp_path / "c64" / "Last Ninja (Side A).d64")
    touch(tmp_path / "c64" / "Last Ninja (Side B).d64")
    assert len(scan(tmp_path)["Last Ninja"].paths) == 2


def test_m3u_amiga_expands_disks_and_hides_them(tmp_path):
    d = tmp_path / "amiga"
    touch(d / "a.adf"), touch(d / "b.adf")
    (d / "Game.m3u").write_text("# lista\na.adf\nb.adf\n")
    games = scan(tmp_path)
    assert set(games) == {"Game"}
    assert [p.name for p in games["Game"].paths] == ["a.adf", "b.adf"]


def test_m3u_for_disc_systems_is_the_rom(tmp_path):
    d = tmp_path / "psx"
    touch(d / "FF (Disc 1).cue"), touch(d / "FF (Disc 2).cue")
    (d / "FF.m3u").write_text("FF (Disc 1).cue\nFF (Disc 2).cue\n")
    games = scan(tmp_path)
    assert set(games) == {"FF"}
    assert games["FF"].paths[0].name == "FF.m3u"


def test_whdload_lha(tmp_path):
    touch(tmp_path / "amiga" / "whdload" / "Turrican2_v1.3.lha")
    g = scan(tmp_path)["Turrican2 v1.3"]
    assert g.system_id == "amiga"


def test_dos_folder_games(tmp_path):
    touch(tmp_path / "dos" / "Doom" / "SETUP.EXE")
    touch(tmp_path / "dos" / "Doom" / "DOOM.EXE")
    touch(tmp_path / "dos" / "Keen" / "dosbox.conf")
    touch(tmp_path / "dos" / "Keen" / "KEEN1.EXE")
    touch(tmp_path / "dos" / "Empty" / "notes.txt")
    touch(tmp_path / "dos" / "stray.exe")
    games = scan(tmp_path)
    assert set(games) == {"Doom", "Keen"}
    assert games["Doom"].primary.name == "DOOM.EXE"
    assert games["Keen"].primary.name == "dosbox.conf"


def test_scummvm_folder_is_the_rom(tmp_path):
    touch(tmp_path / "scummvm" / "Beneath a Steel Sky" / "sky.dnr")
    g = scan(tmp_path)["Beneath a Steel Sky"]
    assert g.primary == tmp_path / "scummvm" / "Beneath a Steel Sky"


def test_sidecar_overrides_everything(tmp_path):
    d = tmp_path / "samling" / "SWOS"
    touch(d / "swos1.adf"), touch(d / "swos2.adf")
    (d / "emu.toml").write_text(
        'title = "Sensible World of Soccer"\nsystem = "amiga"\n'
        'rom = ["swos1.adf", "swos2.adf"]\nemulator = "fs-uae"\n'
        'model = "A1200"\nargs = ["--fullscreen=1"]\n')
    g = scan(tmp_path)["Sensible World of Soccer"]
    assert len(g.paths) == 2 and g.emulator_id == "fs-uae"
    assert g.model == "A1200" and g.extra_args == ("--fullscreen=1",)


def test_broken_sidecar_is_skipped(tmp_path):
    touch(tmp_path / "x" / "emu.toml", b"title = [")
    assert scan(tmp_path) == {}


def test_missing_root_is_ignored(tmp_path):
    assert LibraryScanner([tmp_path / "finns-inte"]).scan() == []
