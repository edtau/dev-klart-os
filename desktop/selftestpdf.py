"""The trial's report: one PDF with the list and the pictures, to keep or to send to someone who can help.

A program of its own, started with what was found as a JSON file. Drawn with cairo and Pango, which GTK brings. The pictures are put in as the JPEG files they are, so the file is
no larger than they. The same results are written into KLART-testlista.md beside it.
"""
from datetime import date
import json
from pathlib import Path
import sys

import cairo
import gi

gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import GdkPixbuf, Pango, PangoCairo  # noqa: E402
import lang  # noqa: E402
import palette  # noqa: E402
import selftest  # noqa: E402
from lang import T  # noqa: E402
from selftest import ABSENT, MARKS, NO, SKIPPED, STEPS, YES  # noqa: E402

WIDTH, HEIGHT, EDGE = 595, 842, 48  # A4 in points.


def rgb(hex_colour):
    return tuple(int(hex_colour[n:n + 2], 16) / 255 for n in (1, 3, 5))


class Pages:
    def __init__(self, path):
        self.surface = cairo.PDFSurface(str(path), WIDTH, HEIGHT)
        self.cr = cairo.Context(self.surface)
        self.y, self.number, self.kept = EDGE, 1, []
        self.colours = palette._STANDARD["LIGHT"]  # Paper is light and KLART's own, whatever the screen shows.

    def layout(self, words, size, bold, width):
        made = PangoCairo.create_layout(self.cr)
        made.set_font_description(Pango.FontDescription(f"Inter, sans {'600 ' if bold else ''}"))
        font = made.get_font_description().copy()
        font.set_absolute_size(size * Pango.SCALE)
        font.set_weight(Pango.Weight.SEMIBOLD if bold else Pango.Weight.NORMAL)
        made.set_font_description(font)
        made.set_width(int(width * Pango.SCALE))
        made.set_wrap(Pango.WrapMode.WORD_CHAR)
        made.set_line_spacing(1.25)
        made.set_text(words, -1)
        return made

    def room(self, height):
        """A new page when this much does not fit."""
        if self.y + height > HEIGHT - EDGE - 14:
            self.turn()

    def turn(self):
        self.foot()
        self.cr.show_page()
        self.y, self.number = EDGE, self.number + 1

    def foot(self):
        made = self.layout(str(self.number), 8, False, 60)
        self.cr.move_to(WIDTH / 2 - made.get_pixel_size()[0] / 2, HEIGHT - 34)
        self.cr.set_source_rgb(*rgb(self.colours["muted"]))
        PangoCairo.show_layout(self.cr, made)

    def text(self, words, size=9.5, bold=False, colour="ink", x=0, after=4, width=None):
        made = self.layout(words, size, bold, (width or WIDTH - 2 * EDGE) - (0 if width else x))
        height = made.get_pixel_size()[1]
        self.room(height)
        self.cr.move_to(EDGE + x, self.y)
        self.cr.set_source_rgb(*rgb(self.colours[colour]))
        PangoCairo.show_layout(self.cr, made)
        self.y += height + after

    def row(self, mark, title, said, colour):
        """A line of the list: its mark, what was tried, and quieter what was seen."""
        wide = 230
        left, right = self.layout(title, 9.5, False, wide), self.layout(said, 9, False, WIDTH - 2 * EDGE - 18 - wide - 12)
        height = max(left.get_pixel_size()[1], right.get_pixel_size()[1] if said else 0)
        self.room(height)
        for made, x, paint in ((self.layout(mark, 10, True, 20), 0, colour), (left, 18, "ink"), (right, 18 + wide + 12, "muted")):
            self.cr.move_to(EDGE + x, self.y)
            self.cr.set_source_rgb(*rgb(self.colours[paint]))
            PangoCairo.show_layout(self.cr, made)
        self.y += height + 5

    def picture(self, path, caption):
        data = Path(path).read_bytes()
        _format, wide, high = GdkPixbuf.Pixbuf.get_file_info(str(path))
        scale = min((WIDTH - 2 * EDGE) / wide, 312 / high)
        self.room(high * scale + 24)
        self.text(caption, 9, True, after=5)
        image = cairo.ImageSurface(cairo.FORMAT_RGB24, wide, high)
        image.set_mime_data(cairo.MIME_TYPE_JPEG, data)  # The PDF gets the file itself.
        self.kept.append((image, data))  # Until the file is written: cairo reads them when it turns the page.
        self.cr.save()
        self.cr.translate(EDGE, self.y)
        self.cr.scale(scale, scale)
        self.cr.set_source_surface(image, 0, 0)
        self.cr.paint()
        self.cr.restore()
        self.y += high * scale + 18

    def end(self):
        self.foot()
        self.surface.finish()


def write(results, facts, folder, today=None, documents=None):
    """(the PDF, the filled list), in folder."""
    today = today or date.today()
    folder.mkdir(parents=True, exist_ok=True)
    computer = selftest.computer(facts)
    computer["Skärm (storlek, upplösning)"] = results["skarm"].said if "skarm" in results else ""
    computer["Datum"] = today.isoformat()
    original = selftest.template(documents or folder.parent)
    pdf = selftest.free_name(folder, f"KLART {T('prov')} {today}", ".pdf")
    listed = selftest.free_name(folder, f"KLART-testlista {today}", ".md")
    listed.write_text(selftest.filled(original, results, computer), encoding="utf-8")
    pages = Pages(pdf)
    pages.text(T("KLART provade datorn"), 22, True, after=6)
    pages.text(f"{today}  ·  {selftest.summary(results)}", 11, colour="muted", after=16)
    for name, said in computer.items():
        if said not in ("", "?") and name != "Datum":
            pages.row("", T(name.partition(" (")[0]), said, "ink")
    bad = [(step, results[step.key]) for step in STEPS if step.key in results and results[step.key].state == NO]
    if bad:
        pages.y += 12
        pages.text(T("Det här gick inte"), 13, True, after=8)
        for step, result in bad:
            pages.row(MARKS[NO], T(step.title), result.said, "danger")
    colours = {YES: "accent", NO: "danger", ABSENT: "muted", SKIPPED: "muted"}
    words = {ABSENT: T("finns inte här"), SKIPPED: T("hoppades över")}
    for group in dict.fromkeys(step.group for step in STEPS):
        steps = [step for step in STEPS if step.group == group and step.key in results]
        if steps:
            pages.y += 12
            pages.room(60)
            pages.text(T(group), 13, True, after=8)
            for step in steps:
                result = results[step.key]
                pages.row(MARKS[result.state], T(step.title), result.said or words.get(result.state, ""), colours[result.state])
    left = selftest.by_hand(original, results)
    if left:
        pages.y += 12
        pages.room(60)
        pages.text(T("Kvar att prova för hand före beta"), 13, True, after=8)
        for row in left:
            pages.text(f"{selftest.OPEN}  {T(row)}".replace("`", ""), after=5)
    pictures = [picture for step in STEPS if step.key in results for picture in results[step.key].pictures]
    if pictures:
        pages.turn()
        pages.text(T("Bilder"), 13, True, after=10)
        for path, caption in pictures:
            pages.picture(path, caption)
    pages.end()
    return pdf, listed


if __name__ == "__main__":
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    lang.use(job["language"])
    print(*write({key: selftest.Result(**found) for key, found in job["results"].items()}, job["facts"], Path(job["folder"])), sep="\n")
