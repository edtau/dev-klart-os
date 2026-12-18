from emu.core import emulators, systems


def test_folder_names_and_aliases_resolve():
    assert systems.find("Amiga").id == "amiga"
    assert systems.find("Amiga 500").id == "amiga"
    assert systems.find("whdload").id == "amiga"
    assert systems.find("genesis").id == "megadrive"
    assert systems.find("ZX_Spectrum").id == "zxspectrum"
    assert systems.find("zx-spectrum").id == "zxspectrum"
    assert systems.find("okänt") is None


def test_unique_extensions_identify_system():
    assert systems.by_unique_extension(".ADF").id == "amiga"
    assert systems.by_unique_extension(".gba").id == "gba"
    assert systems.by_unique_extension(".d64") is None  # delas av flera C=-maskiner
    assert systems.by_unique_extension(".zip") is None


def test_system_ids_unique():
    ids = [s.id for s in systems.SYSTEMS]
    assert len(ids) == len(set(ids))


def test_every_emulator_targets_known_systems():
    known = {s.id for s in systems.SYSTEMS}
    for e in emulators.EMULATORS:
        assert set(e.systems) <= known, e.id
        assert set(e.cores) <= set(e.systems), e.id


def test_emulator_ids_unique():
    ids = [e.id for e in emulators.EMULATORS]
    assert len(ids) == len(set(ids))


def test_for_system_sorted_by_priority():
    amiga = [e.id for e in emulators.for_system("amiga")]
    assert amiga[:2] == ["amiberry", "fs-uae"]
    assert "retroarch" in amiga


def test_many_systems_have_an_emulator():
    covered = {s for e in emulators.EMULATORS for s in e.systems}
    assert len(covered) >= 40
