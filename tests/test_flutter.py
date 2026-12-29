"""Flutter in KLART: the store's part (klart-program places klart-flutter) and klart-flutter's own
logic, without the network: Google's lists, checked unpacking, signing and release numbers."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tarfile
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
import catalog  # noqa: E402

F = runpy.run_path(str(ROOT / "packaging/flutter/klart-flutter"))

MANIFEST = {
    "base_url": "https://storage.googleapis.com/flutter_infra_release/releases",
    "current_release": {"beta": "b" * 40, "dev": "d" * 40, "stable": "a" * 40},
    "releases": [
        {"hash": "b" * 40, "channel": "beta", "version": "3.52.0-1.0.pre", "dart_sdk_version": "3.15.0",
         "archive": "beta/linux/flutter_linux_3.52.0-1.0.pre-beta.tar.xz", "sha256": "1" * 64},
        {"hash": "a" * 40, "channel": "stable", "version": "3.50.4", "dart_sdk_version": "3.14.4",
         "archive": "stable/linux/flutter_linux_3.50.4-stable.tar.xz", "sha256": "4" * 64},
        {"hash": "c" * 40, "channel": "stable", "version": "3.50.3",
         "archive": "stable/linux/flutter_linux_3.50.3-stable.tar.xz", "sha256": "3" * 64},
    ],
}

REPOSITORY = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<sdk:sdk-repository xmlns:sdk="http://schemas.android.com/sdk/android/repo/repository2/03"
    xmlns:common="http://schemas.android.com/repository/android/common/02">
  <license id="android-sdk-license" type="text">Terms</license>
  <channel id="channel-0">stable</channel>
  <channel id="channel-3">canary</channel>
  <remotePackage path="cmdline-tools;latest">
    <revision><major>20</major><minor>0</minor></revision>
    <channelRef ref="channel-3"/>
    <archives><archive><complete><size>1</size><checksum type="sha1">%s</checksum>
      <url>commandlinetools-linux-99999999_latest.zip</url></complete><host-os>linux</host-os></archive></archives>
  </remotePackage>
  <remotePackage path="cmdline-tools;latest">
    <revision><major>19</major><minor>0</minor></revision>
    <channelRef ref="channel-0"/>
    <archives>
      <archive><complete><size>164</size><checksum type="sha1">%s</checksum>
        <url>commandlinetools-mac-13114758_latest.zip</url></complete><host-os>macosx</host-os></archive>
      <archive><complete><size>165</size><checksum type="sha1">%s</checksum>
        <url>commandlinetools-linux-13114758_latest.zip</url></complete><host-os>linux</host-os></archive>
    </archives>
  </remotePackage>
  <remotePackage path="platform-tools"><revision><major>36</major></revision></remotePackage>
  <remotePackage path="platforms;android-35"><channelRef ref="channel-0"/></remotePackage>
  <remotePackage path="platforms;android-36"><channelRef ref="channel-0"/></remotePackage>
  <remotePackage path="platforms;android-37"><channelRef ref="channel-3"/></remotePackage>
  <remotePackage path="build-tools;35.0.1"><channelRef ref="channel-0"/></remotePackage>
  <remotePackage path="build-tools;36.0.0"><channelRef ref="channel-0"/></remotePackage>
  <remotePackage path="build-tools;36.1.0"><channelRef ref="channel-0"/></remotePackage>
  <remotePackage path="build-tools;37.0.0-rc1"><channelRef ref="channel-0"/></remotePackage>
</sdk:sdk-repository>""" % ("9" * 40, "8" * 40, "7" * 40)

GRADLE = """plugins {
    id("com.android.application")
    id("kotlin-android")
    id("dev.flutter.flutter-gradle-plugin")
}

android {
    namespace = "se.edtau.min_app"
    compileSdk = flutter.compileSdkVersion

    defaultConfig {
        applicationId = "se.edtau.min_app"
        minSdk = flutter.minSdkVersion
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    buildTypes {
        release {
            // TODO: Add your own signing config for the release build.
            // Signing with the debug keys for now, so `flutter run --release` works.
            signingConfig = signingConfigs.getByName("debug")
        }
    }
}
"""


class Manifests(unittest.TestCase):
    def test_flutter_takes_the_current_stable_release_and_its_checksum(self):
        release = F["stable_release"](MANIFEST)
        self.assertEqual(release["version"], "3.50.4")
        self.assertEqual(release["url"], "https://storage.googleapis.com/flutter_infra_release/releases/"
                                         "stable/linux/flutter_linux_3.50.4-stable.tar.xz")
        self.assertEqual(release["sha256"], "4" * 64)

    def test_a_list_pointing_elsewhere_is_refused(self):
        for change in ({"base_url": "http://example.com/releases"},
                       {"releases": [dict(MANIFEST["releases"][1], archive="../../etc/passwd")]},
                       {"releases": [dict(MANIFEST["releases"][1], sha256="")]}):
            with self.assertRaises(ValueError):
                F["stable_release"](dict(MANIFEST, **change))

    def test_android_tools_are_the_stable_linux_archive(self):
        tools = F["cmdline_tools"](REPOSITORY)
        self.assertEqual(tools["url"], "https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip")
        self.assertEqual((tools["kind"], tools["checksum"], tools["size"], tools["version"]), ("sha1", "7" * 40, 165, "19.0"))

    def test_the_android_platform_flutter_builds_against(self):
        """Eddie, 29 Dec: flutter doctor found no Android SDK, since only Android's command-line
        and platform tools were installed and platforms/ was empty."""
        self.assertEqual(F["android_packages"](REPOSITORY, 36), ["platforms;android-36", "build-tools;36.1.0"])
        self.assertEqual(F["android_packages"](REPOSITORY, 35), ["platforms;android-35", "build-tools;35.0.1"])
        self.assertEqual(F["android_packages"](REPOSITORY, None), ["platforms;android-36", "build-tools;36.1.0"],
                         "never the canary's 37")
        self.assertEqual(F["android_packages"]("<sdk-repository/>", 36), [])
        with tempfile.TemporaryDirectory() as tmp:
            flutter = Path(tmp) / "flutter"
            kotlin = flutter / "packages/flutter_tools/gradle/src/main/kotlin/FlutterExtension.kt"
            kotlin.parent.mkdir(parents=True)
            kotlin.write_text("open class FlutterExtension {\n    val compileSdkVersion: Int = 36\n    val minSdkVersion: Int = 24\n")
            self.assertEqual(F["compile_sdk"](flutter), 36)
            kotlin.unlink()
            groovy = flutter / "packages/flutter_tools/gradle/src/main/groovy/flutter.groovy"
            groovy.parent.mkdir(parents=True)
            groovy.write_text("class FlutterExtension {\n    public final int compileSdkVersion = 35\n")
            self.assertEqual(F["compile_sdk"](flutter), 35)
            self.assertIsNone(F["compile_sdk"](Path(tmp) / "saknas"))
            sdk = Path(tmp) / "Sdk"
            (sdk / "platforms/android-36").mkdir(parents=True)
            self.assertEqual(F["missing_android"](["platforms;android-36", "build-tools;36.1.0"], sdk), ["build-tools;36.1.0"])

    def test_android_list_with_a_strange_address_is_refused(self):
        with self.assertRaises(ValueError):
            F["cmdline_tools"](REPOSITORY.replace("commandlinetools-linux-13114758_latest.zip", "../evil.zip"))
        with self.assertRaises(ValueError):
            F["cmdline_tools"]("<sdk-repository/>")


class Unpacking(unittest.TestCase):
    def test_flutter_is_unpacked_whole_or_not_at_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            archive = tmp / "flutter.tar.xz"
            with tarfile.open(archive, "w:xz") as tar:
                for name, data in (("flutter/bin/flutter", b"#!/bin/sh\n"), ("flutter/version", b"3.50.4")):
                    info = tarfile.TarInfo(name)
                    info.size, info.mode = len(data), 0o755
                    tar.addfile(info, io.BytesIO(data))
            target = tmp / "share/klart/flutter"
            F["unpack_flutter"](archive, target)
            self.assertEqual((target / "version").read_text(), "3.50.4")
            self.assertTrue(os.access(target / "bin/flutter", os.X_OK))
            self.assertEqual([p.name for p in target.parent.iterdir()], ["flutter"])  # Nothing half-made beside it.
            empty = tmp / "empty.tar.xz"
            with tarfile.open(empty, "w:xz"):
                pass
            with self.assertRaises(ValueError):
                F["unpack_flutter"](empty, target)
            self.assertTrue((target / "bin/flutter").exists())  # The old one stays.

    def test_android_tools_land_in_latest_with_their_execute_bits(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            archive = tmp / "tools.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                info = zipfile.ZipInfo("cmdline-tools/bin/sdkmanager")
                info.external_attr = 0o755 << 16
                zf.writestr(info, "#!/bin/sh\n")
                zf.writestr("cmdline-tools/lib/sdkmanager.jar", "jar")
                zf.writestr("cmdline-tools/../../evil", "no")
                zf.writestr("other/file", "no")
            latest = F["unpack_cmdline_tools"](archive, tmp / "Sdk")
            self.assertEqual(latest, tmp / "Sdk/cmdline-tools/latest")
            self.assertTrue(os.access(latest / "bin/sdkmanager", os.X_OK))
            self.assertTrue((latest / "lib/sdkmanager.jar").is_file())
            self.assertFalse((tmp / "evil").exists())
            self.assertFalse((tmp / "Sdk/other").exists())

    def test_a_file_that_does_not_match_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f"
            path.write_bytes(b"data")
            F["checked"](path, "sha256", hashlib.sha256(b"data").hexdigest())
            self.assertTrue(path.exists())
            with self.assertRaises(ValueError):
                F["checked"](path, "sha1", "0" * 40)
            self.assertFalse(path.exists())


class Release(unittest.TestCase):
    def test_gradle_signs_with_the_upload_key_from_the_environment(self):
        text, state = F["patch_gradle"](GRADLE)
        self.assertEqual(state, "patched")
        self.assertIn('System.getenv("KLART_UPLOAD_KEYSTORE")', text)
        self.assertIn('keyAlias = "upload"', text)
        self.assertLess(text.index("signingConfigs {"), text.index("    buildTypes {"))
        self.assertIn('signingConfigs.getByName("release") else signingConfigs.getByName("debug")', text)
        # Once is enough, and a file KLART does not know is left alone.
        self.assertEqual(F["patch_gradle"](text), (text, "already"))
        self.assertEqual(F["patch_gradle"]("android { }"), ("android { }", "unknown"))

    def test_the_app_id_and_the_build_number(self):
        self.assertEqual(F["application_id"](GRADLE), "se.edtau.min_app")
        text, version = F["bump_build"]("name: min_app\nversion: 1.2.3+4\n")
        self.assertEqual((text, version), ("name: min_app\nversion: 1.2.3+5\n", "1.2.3+5"))
        self.assertEqual(F["bump_build"]("version: 1.0.0\n")[1], "1.0.0+1")
        with self.assertRaises(ValueError):
            F["bump_build"]("name: x\n")

    def test_names_and_ids_google_play_takes(self):
        self.assertTrue(F["valid_name"]("min_app"))
        for bad in ("Min App", "1app", "flutter", "app-namn", ""):
            self.assertFalse(F["valid_name"](bad), bad)
        self.assertTrue(F["valid_org"]("se.edtau"))
        for bad in ("com.example", "com.example.foo", "edtau", "Se.Edtau", "se..edtau"):
            self.assertFalse(F["valid_org"](bad), bad)

    def test_ios_is_built_on_a_mac_without_secrets(self):
        workflow = F["IOS_WORKFLOW"]
        self.assertIn("runs-on: macos-latest", workflow)
        self.assertIn("flutter build ios --release --no-codesign", workflow)
        self.assertNotIn("secrets.", workflow)

    def test_missing_system_tools_send_you_to_program(self):
        self.assertEqual(F["missing_tools"](lambda tool: "/usr/bin/" + tool), [])
        self.assertIn("java", F["missing_tools"](lambda tool: None if tool == "java" else "/usr/bin/" + tool))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = F["cmd_install"]([], which=lambda tool: None if tool == "java" else "/usr/bin/" + tool)
        self.assertEqual(code, 1)
        self.assertIn("Program", out.getvalue())


class Chrome(unittest.TestCase):
    """Eddie, 29 Dec: Chrome should be there for development. Flutter runs web apps only in Chrome,
    so KLART brings Chromium with Flutter and tells Flutter where it is."""

    def test_flutter_brings_chromium_and_chromium_is_in_program(self):
        self.assertIn("chromium", catalog.BY_KEY["flutter"].packages)
        offer = catalog.BY_KEY["chromium"]
        self.assertEqual((offer.category, offer.command, offer.packages), ("internet", "chromium", ("chromium", "chromium-l10n")))
        self.assertIn("Flutter", offer.sv)
        own = runpy.run_path(str(ROOT / "packaging/klart-program"))["own_packages"](catalog.BY_KEY["flutter"], catalog)
        self.assertNotIn("chromium", own, "removing Flutter leaves Chromium")

    def test_flutter_finds_it_in_the_terminal_vscodium_and_the_session(self):
        self.assertEqual(F["chrome"](lambda path: path == "/usr/bin/chromium"), "/usr/bin/chromium")
        self.assertIsNone(F["chrome"](lambda path: False))
        text = F["wrapper"]("/home/a/.local/share/klart/flutter")
        self.assertIn('exec "/home/a/.local/share/klart/flutter/bin/flutter" "$@"', text)
        self.assertIn('export CHROME_EXECUTABLE="$chrome"', text)
        self.assertIn('settings.setdefault("dart.env", {})["CHROME_EXECUTABLE"] = chrome()',
                      (ROOT / "packaging/flutter/klart-flutter").read_text())
        profile = (ROOT / "live/config/includes.chroot/etc/profile.d/klart.sh").read_text()
        self.assertIn("export CHROME_EXECUTABLE=/usr/bin/chromium", profile.split("exec klart-session")[0])

    def test_the_wrapper_never_replaces_a_flutter_of_your_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir = Path(tmp) / "bin"
            glb = F["link_commands"].__globals__
            saved = glb["BIN"], glb["FLUTTER"]
            glb["BIN"], glb["FLUTTER"] = bin_dir, Path(tmp) / "flutter"
            try:
                bin_dir.mkdir()
                (bin_dir / "flutter").symlink_to("/old/flutter")
                F["link_commands"]()
                self.assertIn(F["WRAPPER_MARK"], (bin_dir / "flutter").read_text())
                self.assertTrue(os.access(bin_dir / "flutter", os.X_OK))
                self.assertEqual(os.readlink(bin_dir / "dart"), str(Path(tmp) / "flutter/bin/dart"))
                (bin_dir / "flutter").write_text("#!/bin/sh\nexec my-own-flutter\n")
                F["link_commands"]()
                self.assertEqual((bin_dir / "flutter").read_text(), "#!/bin/sh\nexec my-own-flutter\n")
            finally:
                glb["BIN"], glb["FLUTTER"] = saved


class Store(unittest.TestCase):
    def setUp(self):
        self.H = runpy.run_path(str(ROOT / "packaging/klart-program"))

    def test_flutter_is_offered_with_the_system_part_from_debian(self):
        offer = catalog.BY_KEY["flutter"]
        self.assertTrue(offer.kit)
        self.assertEqual((offer.category, offer.command), ("code", "klart-flutter"))
        self.assertTrue({"default-jdk-headless", "git", "clang", "cmake", "ninja-build", "libgtk-3-dev",
                         "mesa-utils"} <= set(offer.packages), "mesa-utils: eglinfo for flutter doctor")
        self.assertEqual(catalog.install_command(offer), ["sudo", "/usr/sbin/klart-program", "install", "flutter"])

    def test_removing_flutter_leaves_what_other_programs_need(self):
        own = self.H["own_packages"](catalog.BY_KEY["flutter"], catalog)
        for shared in ("git", "unzip", "zip"):
            self.assertNotIn(shared, own)
        self.assertIn("clang", own)
        self.assertEqual(self.H["own_packages"](catalog.BY_KEY["gimp"], catalog), ("gimp",))

    def test_the_kit_is_placed_after_apt_and_removed_again(self):
        calls = []

        def fake_run(args, **kw):
            calls.append(args)
            own = self.H["own_packages"](catalog.BY_KEY["flutter"], catalog)
            return type("Done", (), {"returncode": 0, "stdout": "".join(f"Remv {p} [1]\n" for p in own)})()

        def fake_apt(args):
            calls.append(["APT", *args])
            return 0, ""
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as share:
            kit = Path(share) / "flutter"
            kit.mkdir()
            for name in ("klart-flutter", "flutter.desktop", "flutter.svg"):
                (kit / name).write_text(name)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = self.H["main"](["install", "flutter"], catalog, fake_run, fake_apt, Path(root), Path(share))
            self.assertEqual(code, 0, out.getvalue())
            self.assertEqual(calls[-1][:4], ["APT", "install", "-y", "--no-remove"])
            link = Path(root) / "usr/local/bin/klart-flutter"
            self.assertEqual(os.readlink(link), str(kit / "klart-flutter"))
            self.assertTrue((Path(root) / "usr/local/share/applications/klart-flutter.desktop").is_file())
            self.assertTrue((Path(root) / "usr/local/share/icons/hicolor/scalable/apps/klart-flutter.svg").is_file())
            self.assertIn("Klart att starta", out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()):
                code = self.H["main"](["remove", "flutter"], catalog, fake_run, fake_apt, Path(root), Path(share))
            self.assertEqual(code, 0)
            self.assertNotIn("git", calls[-1])
            left = [p for p in Path(root).rglob("*") if not p.is_dir()]
            self.assertEqual(left, [])

    def test_the_package_carries_the_kit(self):
        deb = (ROOT / "scripts/desktop-deb").read_text()
        self.assertIn('for name in ("klart-flutter", "flutter.desktop", "flutter.svg"):', deb)
        self.assertIn("usr/share/klart/flutter/klart-flutter", (ROOT / "scripts/check-iso").read_text())
        self.assertTrue(os.access(ROOT / "packaging/flutter/klart-flutter", os.X_OK))
        entry = (ROOT / "packaging/flutter/flutter.desktop").read_text()
        self.assertIn("Exec=klart-flutter", entry)
        self.assertIn("Icon=klart-flutter", entry)
        json.dumps(entry)


if __name__ == "__main__":
    unittest.main()
