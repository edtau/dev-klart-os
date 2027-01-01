"""LibreOffice itself opens what manuscript.py wrote, says yes to everything and no to everything, and the text
is what it should be, with its formatting. tracked_trial.py: needs soffice and python3-uno, as on KLART."""
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import manuscript  # noqa: E402
import proof  # noqa: E402
import uno  # noqa: E402
from com.sun.star.beans import PropertyValue  # noqa: E402

PAGE = """<html><body><h1>Kapitel 1</h1><p>Det regnade när Maja klev av bussen, och <i>regn kappan</i> hängde kvar &amp; torkade &lt;inte&gt;.</p>
<p>Hon gick <b>gick</b> hem.&nbsp; &nbsp;Tre&nbsp;mellanslag. "Dem kom", sa han.</p><table><tr><td>Cell ett är fell.</td><td>Två</td></tr></table>
<p>Ett or<i>d som</i> delas av stilar.</p><h1>Kapitel 2</h1><p>Slutet var <a href="http://x.se">ett stor lättnad</a>, <br>sa hon.</p><p></p>
<p>Sist å minst.</p></body></html>"""
FIX = {"regn kappan": "regnkappan", "gick gick": "gick", "Dem kom": "De kom", "är fell": "är fel", "ett stor": "en stor", "Sist å": "Sist och", "Ett ord som": "Ett ord, som"}


def fixed(text):
    for old, new in FIX.items():
        text = text.replace(old, new)
    return text


class Office:
    def __init__(self, home):
        self.pipe = f"klart{time.time_ns()}"
        self.run = subprocess.Popen(["soffice", "--headless", "--norestore", f"-env:UserInstallation=file://{home}/lo", f"--accept=pipe,name={self.pipe};urp;"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        local = uno.getComponentContext()
        find = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
        for _ in range(120):
            try:
                self.context = find.resolve(f"uno:pipe,name={self.pipe};urp;StarOffice.ComponentContext")
                break
            except Exception:
                time.sleep(.5)
        self.desktop = self.context.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", self.context)
        self.dispatch = self.context.ServiceManager.createInstanceWithContext("com.sun.star.frame.DispatchHelper", self.context)

    def open(self, path):
        return self.desktop.loadComponentFromURL(Path(path).resolve().as_uri(), "_blank", 0, (PropertyValue("Hidden", 0, True, 0),))

    def texts(self, path, say=None):
        """The paragraphs after saying yes or no to every change, and how many changes there were."""
        document = self.open(path)
        count = len(list(iter_(document.getRedlines())))
        if say:
            self.dispatch.executeDispatch(document.CurrentController.Frame, f".uno:{say}AllTrackedChanges", "", 0, ())
        out = []
        for paragraph in iter_(document.Text):
            if paragraph.supportsService("com.sun.star.text.TextTable"):
                out += [paragraph.getCellByName(name).String for name in paragraph.getCellNames()]
            else:
                out.append(paragraph.String)
        looks = {part.String.strip(): (part.CharPosture.value, int(part.CharWeight)) for paragraph in iter_(document.Text)
                 if paragraph.supportsService("com.sun.star.text.Paragraph") for part in iter_(paragraph) if part.String.strip()}
        document.close(True)
        return [text for text in out if text.strip()], count, looks


def iter_(holder):
    each = holder.createEnumeration()
    while each.hasMoreElements():
        yield each.nextElement()


def main():
    with tempfile.TemporaryDirectory() as home:
        home = Path(home)
        (home / "bok.html").write_text(PAGE)
        for suffix, name in ((".odt", "writer8"), (".docx", "MS Word 2007 XML")):
            subprocess.run(["soffice", "--headless", f"-env:UserInstallation=file://{home}/lo", "--infilter=HTML (StarWriter)", "--convert-to",
                            f"{suffix[1:]}:{name}", "--outdir", str(home), str(home / "bok.html")], check=True, capture_output=True, timeout=180)
        office = Office(home)
        try:
            for suffix in (".odt", ".docx"):
                source = home / f"bok{suffix}"
                book = manuscript.Manuscript(source)
                first, _count, before = office.texts(source)
                assert first == [text for text in book.paragraphs if text.strip()], (first, book.paragraphs)
                edits = {index: [(change, True) for change in proof.changes(text, fixed(text))] for index, text in enumerate(book.paragraphs)}
                total = sum(map(len, edits.values()))
                shown = book.save(home / f"sparad{suffix}", edits)
                yes, count, looks = office.texts(shown, "Accept")
                assert count >= total, (count, total)
                assert yes == [fixed(text) for text in first], yes
                assert looks["regnkappan"] == before["regn kappan"], (looks, before)
                no, _count, looks = office.texts(shown, "Reject")
                assert no == first, no
                assert looks["regn kappan"] == before["regn kappan"]
                clean = book.save(home / f"klar{suffix}", {index: [(change, False) for change, _ in found] for index, found in edits.items()})
                done, count, _looks = office.texts(clean)
                assert (done, count) == ([fixed(text) for text in first], 0), (done, count)
                print(f"PASS {suffix}: {total} changes, yes and no to all of them in LibreOffice, and written for real", flush=True)
        finally:
            office.desktop.terminate()
            office.run.wait(30)


if __name__ == "__main__":
    main()
