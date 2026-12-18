from pathlib import Path

from emu.core.launcher import Launcher, amiga_model, render_args

from .conftest import installed


class FakeRunner:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def __call__(self, command, terminal):
        if self.fail:
            raise FileNotFoundError("borta")
        self.calls.append((list(command), terminal))


def test_render_drops_tokens_and_groups_without_values():
    tpl = ("--model", "{model}"), ("-1", "{disk1}"), "--x={kick}", "{rom}", "-G"
    assert render_args(tpl, {"model": "A500", "rom": "/a.adf"}) == [
        "--model", "A500", "/a.adf", "-G"]


def test_amiga_model_defaults_and_aga_tag(game_factory):
    assert amiga_model(game_factory("Lemmings")) == "A500"
    assert amiga_model(game_factory("Alien Breed", tags=("AGA",))) == "A1200"
    assert amiga_model(game_factory("X", model="A4000")) == "A4000"
    assert amiga_model(game_factory("CD", "cd32", "/r/cd.cue")) == "CD32"
    assert amiga_model(game_factory("Mario", "nes", "/r/m.nes")) is None


def test_fs_uae_multi_disk_without_kickstart_uses_aros(game_factory):
    g = game_factory("Monkey Island", "amiga", "/r/mi1.adf", "/r/mi2.adf", "/r/mi3.adf")
    cmd = Launcher().build_command(g, installed("fs-uae", "fs-uae"))
    assert cmd == [
        "fs-uae", "--amiga_model=A500", "--floppy_drive_0=/r/mi1.adf",
        "--floppy_image_0=/r/mi1.adf", "--floppy_image_1=/r/mi2.adf",
        "--floppy_image_2=/r/mi3.adf",
    ]


def test_fs_uae_with_kickstart(game_factory):
    launcher = Launcher(kickstarts={"A1200": Path("/k/kick31.rom")})
    g = game_factory("Banshee", "amiga", "/r/b.adf", tags=("AGA",))
    cmd = launcher.build_command(g, installed("fs-uae", "fs-uae"))
    assert "--amiga_model=A1200" in cmd and "--kickstart_file=/k/kick31.rom" in cmd


def test_amiberry_whdload_uses_autoload(game_factory):
    g = game_factory("Turrican", "amiga", "/r/Turrican.lha")
    assert Launcher().build_command(g, installed("amiberry", "amiberry")) == [
        "amiberry", "--autoload", "/r/Turrican.lha", "-G"]


def test_amiberry_floppies(game_factory):
    g = game_factory("Lotus", "amiga", "/r/l1.adf", "/r/l2.adf")
    assert Launcher().build_command(g, installed("amiberry", "amiberry")) == [
        "amiberry", "--model", "A500", "-0", "/r/l1.adf", "-1", "/r/l2.adf", "-G"]


def test_retroarch_core_and_flatpak_command(game_factory):
    ra = installed("retroarch", "flatpak", "run", "org.libretro.RetroArch",
                   cores={"nes": Path("/c/mesen_libretro.so")})
    g = game_factory("Micro Mages", "nes", "/r/mm.nes")
    assert Launcher().build_command(g, ra) == [
        "flatpak", "run", "org.libretro.RetroArch", "-L", "/c/mesen_libretro.so", "/r/mm.nes"]


def test_mame_uses_set_name(game_factory):
    g = game_factory("Pac-Man", "arcade", "/r/arcade/pacman.zip")
    assert Launcher().build_command(g, installed("mame", "mame")) == [
        "mame", "-rompath", "/r/arcade", "pacman"]


def test_dosbox_conf_and_extra_args(game_factory):
    g = game_factory("Doom", "dos", "/r/dos/doom/dosbox.conf", extra_args=("-fullscreen",))
    assert Launcher().build_command(g, installed("dosbox-staging", "dosbox")) == [
        "dosbox", "-conf", "/r/dos/doom/dosbox.conf", "-fullscreen"]


def test_launch_runs_detached_or_in_terminal(game_factory):
    runner = FakeRunner()
    launcher = Launcher(runner=runner)
    zork = game_factory("Zork", "if", "/r/zork1.z5")
    res = launcher.launch(zork, installed("frotz", "frotz"))
    assert res.ok and runner.calls == [(["frotz", "/r/zork1.z5"], True)]


def test_launch_refuses_unsupported_extension(game_factory):
    glulx = game_factory("Counterfeit Monkey", "if", "/r/cm.gblorb")
    res = Launcher(runner=FakeRunner()).launch(glulx, installed("frotz"))
    assert not res.ok


def test_launch_reports_os_errors(game_factory):
    res = Launcher(runner=FakeRunner(fail=True)).launch(
        game_factory("X", "nes", "/r/x.nes"), installed("mesen"))
    assert not res.ok and "borta" in res.message


def test_retroarch_without_core_for_system_cannot_run(game_factory):
    ra = installed("retroarch", cores={"nes": Path("/c/x.so")})
    assert not ra.can_run(game_factory("S", "snes", "/r/s.sfc"))


def test_blastem_gets_the_rom(game_factory):
    g = game_factory("Sonic", "megadrive", "/r/sonic.gen")
    assert Launcher().build_command(g, installed("blastem", "/usr/games/blastem")) == [
        "/usr/games/blastem", "/r/sonic.gen"]
