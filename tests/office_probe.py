"""Integration with real LibreOffice in a temporary unprivileged Wayland session."""
from pathlib import Path
import os
import sys
import subprocess
import tempfile
import time
import uno
from com.sun.star.beans import PropertyValue
from com.sun.star.lang import Locale
from com.sun.star.script import CannotConvertException

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
from model import DEFAULTS, app_environment, before_start
import palette


def prop(name, value):
    arg = PropertyValue()
    arg.Name, arg.Value = name, value
    return arg


def probe(root, mode, theme=""):
    pipe = "klart_test_" + os.urandom(8).hex()
    dark = mode == "dark"
    prefs = dict(DEFAULTS, dark=dark, theme=theme)
    palette.use(theme)
    if theme:  # As the desktop writes a colour theme for other programs (ui.write_gtk_themes).
        folder = Path.home() / ".local/share/themes" / palette.gtk_theme_name() / "gtk-3.0"
        folder.mkdir(parents=True, exist_ok=True)
        for name, night in palette.GTK3_FILES:
            (folder / name).write_text(palette.gtk3_css(name, night or palette.dark_only()))
        mode = f"{theme}-{mode}"
    before_start("libreoffice", prefs, root / "profile/user")
    env = dict(os.environ, **app_environment("libreoffice", prefs))
    proc = subprocess.Popen(["libreoffice", "-env:UserInstallation=" + (root / "profile").as_uri(),
                             "--norestore", "--nologo", "--nodefault", "--nofirststartwizard",
                             "--accept=pipe,name=" + pipe + ";urp;StarOffice.ComponentContext"], env=env)
    try:
        local = uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
        for _ in range(150):
            try:
                ctx = resolver.resolve("uno:pipe,name=" + pipe + ";urp;StarOffice.ComponentContext")
                break
            except Exception as err:
                if proc.poll() is not None:
                    raise RuntimeError("Office exited before startup") from err
                time.sleep(.2)
        else:
            raise TimeoutError("Office startup")
        def service(name):
            return ctx.ServiceManager.createInstanceWithContext("com.sun.star." + name, ctx)
        provider = service("configuration.ConfigurationProvider")
        def config(path):
            return provider.createInstanceWithArguments("com.sun.star.configuration.ConfigurationAccess",
                                                        (prop("nodepath", path),))
        style = config("/org.openoffice.Office.Common/Misc").getPropertyValue("SymbolStyle")
        print("OFFICE", mode, "SymbolStyle", style, flush=True)
        desk = service("frame.Desktop")
        for app, ext, native, pdf in (("swriter","odt","writer8","writer_pdf_Export"),
                                      ("scalc","ods","calc8","calc_pdf_Export")):
            doc = desk.loadComponentFromURL("private:factory/" + app, "_blank", 0, ())
            if ext == "odt":
                doc.Text.String = "KLART OS   Åäö"
                locale = Locale("sv", "SE", "")
                checker = service("linguistic2.LinguServiceManager").getSpellChecker()
                assert checker.hasLocale(locale)
                # UNO also exposes XSpellChecker1.isValid, which takes a language ID.
                def valid(word):
                    try:
                        return checker.isValid(word, locale, ())
                    except CannotConvertException:
                        return checker.isValid(word, 0x041D, ())  # sv-SE
                assert valid("svenska")
                assert not valid("qzxqzxqz")
                print("PASS LibreOffice Swedish spellcheck", mode, flush=True)
                cursor = doc.Text.createTextCursor()
                cursor.gotoEnd(True)
                cursor.CharColor = 0x794221
            else:
                sheet = doc.Sheets.getByIndex(0)
                sheet.getCellRangeByName("A1").Value = 21
                sheet.getCellRangeByName("B1").Formula = "=A1*2"
            file = (root / ("prov." + ext)).as_uri()
            doc.storeAsURL(file, (prop("FilterName", native),))
            time.sleep(2)
            subprocess.run(["grim", f"evidence/{app}-{mode}.png"], check=True)
            from PIL import Image, ImageStat
            # A dark-on-dark Sifr toolbar can pass the UNO checks but is unusable.
            with Image.open(f"evidence/{app}-{mode}.png") as snap:
                toolbar = snap.convert("L").crop((8, 72, 360, 103))
                stats = ImageStat.Stat(toolbar)
                print("METRIC", mode, app, "toolbar", [round(v) for v in (*stats.mean, *stats.stddev)], flush=True)
                assert (stats.mean[0] < 120 if dark else stats.mean[0] > 145) and stats.stddev[0] > 18, (stats.mean, stats.stddev)
                if app == "scalc":
                    # The 1280x720 Labwc job uses the default Calc layout.
                    # Sifr's fx/sum strokes need a contrasting formula strip.
                    strip = snap.convert("L").crop((175, 151, 218, 180))
                    stats = ImageStat.Stat(strip)
                    assert (stats.mean[0] < 120 if dark else stats.mean[0] > 145) and stats.stddev[0] > 18, (stats.mean, stats.stddev)
                    print("PASS", mode, "Calc formula strip contrast")
            doc.close(True)
            saved = desk.loadComponentFromURL(file, "_blank", 0, (prop("Hidden", True),))
            if ext == "odt":
                assert saved.Text.String == "KLART OS   Åäö"
                cursor = saved.Text.createTextCursor()
                cursor.gotoEnd(True)
                assert cursor.CharColor == 0x794221
            else:
                cell = saved.Sheets.getByIndex(0).getCellRangeByName("B1")
                assert cell.Formula == "=A1*2" and cell.Value == 42
            output = root / (app + ".pdf")
            saved.storeToURL(output.as_uri(), (prop("FilterName", pdf),))
            saved.close(True)
            assert output.read_bytes().startswith(b"%PDF-")
            subprocess.run(["pdfinfo", str(output)], check=True, stdout=subprocess.DEVNULL)
            print("PASS", mode, app, "open, save, reopen and PDF", flush=True)
        desk.terminate()
        proc.wait(timeout=15)
        assert style == ("sifr_dark" if dark else "sifr"), style
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    assert os.getuid() != 0 and os.environ.get("WLR_BACKENDS") == "headless"
    for mode, theme in (("light", ""), ("dark", ""), ("dark", "c64"), ("dark", "skog")):
        with tempfile.TemporaryDirectory() as tmp:
            probe(Path(tmp), mode, theme)
