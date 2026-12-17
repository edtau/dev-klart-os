"""Integration with real LibreOffice in a temporary unprivileged Wayland session."""
from pathlib import Path
import os
import subprocess
import tempfile
import time
import uno
from com.sun.star.beans import PropertyValue


def prop(name, value):
    arg = PropertyValue()
    arg.Name, arg.Value = name, value
    return arg


def probe(root, mode):
    pipe = "klart_test_" + os.urandom(8).hex()
    env = dict(os.environ, GTK_THEME="KLART" + (":office-dark" if mode == "dark" else ""),
               SAL_USE_VCLPLUGIN="gtk3")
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
            except Exception:
                if proc.poll() is not None:
                    raise RuntimeError("Office exited before startup")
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
        print("OFFICE", ctx.getValueByName("/singletons/com.sun.star.util.theMacroExpander").expandMacros("${CONFIGURATION_LAYERS}"), flush=True)
        desk = service("frame.Desktop")
        for app, ext, native, pdf in (("swriter","odt","writer8","writer_pdf_Export"),
                                      ("scalc","ods","calc8","calc_pdf_Export")):
            doc = desk.loadComponentFromURL("private:factory/" + app, "_blank", 0, ())
            if ext == "odt":
                doc.Text.String = "KLART OS   Åäö"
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
        assert style == "sifr", style
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    assert os.getuid() != 0 and os.environ.get("WLR_BACKENDS") == "headless"
    for mode in ("light", "dark"):
        with tempfile.TemporaryDirectory() as tmp:
            probe(Path(tmp), mode)
