"""AI-modeller in Utforskaren: a store for the models behind the local AI. What is on the computer comes
first, then what fits it, then what asks for more memory. Several can be fetched and kept side by side; the
AI window and Inställningar → AI choose among them. The list is models.py.

Nothing is asked of the internet until Hämta or a search on Hugging Face is chosen.
"""
import threading
import weakref

# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, P, Column, HeaderSearch, add, box, button, label, launch, mark, message, run_async, scroll, side_panel
from gi.repository import GLib, Gtk, Pango
import ai
import create
import design
import hf
import models

EDGE = 9  # The rows', and so the headings' and the line's above them.
PAGES = weakref.WeakSet()  # Every page that shows the models now, to be told when one has come.
SHOP = models.Shop(ai.Ollama)
FETCHING = models.Fetching(lambda: SHOP, lambda name: GLib.idle_add(told, name),
                           lambda work: threading.Thread(target=work, daemon=True).start())


def told(name):
    for page in list(PAGES):
        page.fetched(name)
    return False


class Row(Gtk.ListBoxRow):
    """A model: its name and what it is good for, its size, and Hämta or Ta bort."""

    def __init__(self, page, model, here):
        super().__init__(selectable=False)
        self.page, self.model, self.here = page, model, here
        line = box(space=12)
        line.set_border_width(EDGE)
        words = add(line, box(True, space=2), True)
        name = add(words, label(T(model.name), "program-name", limit=44, raw=True))
        name.set_ellipsize(Pango.EllipsizeMode.END)
        self.about = add(words, label("", "small", raw=True))
        self.about.set_line_wrap(True)
        self.about.set_max_width_chars(60)
        self.bar = add(words, Gtk.ProgressBar())
        self.bar.set_no_show_all(True)
        self.size = add(line, label("", "small", raw=True))
        self.action = add(line, Gtk.Button(valign=Gtk.Align.CENTER))
        self.action.connect("clicked", lambda *_: self.act())
        self.add(line)
        self.show_all()
        self.update()

    def update(self):
        model, state = self.model, FETCHING.now.get(self.model.key)
        busy = FETCHING.busy(model.key)
        text = T(model.about)
        if model.key in create.KINDS:  # The time matters more than the size.
            text += "  " + create.pace_text(create.KINDS[model.key], self.page.hardware.avx2)
        if state and state["error"]:
            text = state["error"]
        elif busy:
            text = T("Hämtar …") if state["done"] is None else T("Hämtar … {n} %", n=int(state["done"] * 100))
        elif self.here:
            used = self.page.used(model.key)
            text += "  " + T("Används i {uses}.", uses=", ".join(used)) if used else ""
        elif model.key in self.page.advised:
            text += "  " + T("Rekommenderas här.")
        self.about.set_text(text)
        self.bar.set_visible(busy)
        self.bar.set_fraction(state["done"] or 0 if busy else 0)
        size = ai.size_text(model.size)
        self.size.set_text(size if self.here or model.fits(self.page.hardware.ram_gb) else
                           size + " · " + T("minst {n} GB minne", n=model.memory))
        title = "Avbryt" if busy else "Ta bort" if self.here else "Hämta"
        self.action.set_label(T(title))
        self.action.get_accessible().set_name(T(title) + " " + T(model.name))
        self.action.set_visible(self.page.ready or self.here or model.key in create.KINDS)

    def act(self):
        if FETCHING.busy(self.model.key):
            FETCHING.stop(self.model.key)
        elif self.here:
            self.page.remove(self.model)
        else:
            self.page.fetch(self.model)


class ModelsPage(Gtk.Box):
    def __init__(self, win):
        super().__init__()
        self.win, self.links, self.use = win, {}, None
        self.hardware = ai.read_hardware()
        self.advice = ai.recommend(self.hardware)
        self.advised = {self.advice.text, self.advice.code}
        self.here, self.ready, self.found, self.asking = {}, False, None, False
        self.finder = HeaderSearch("Sök modell", "Sök modell")
        self.search = self.finder.entry
        self.search.connect("search-changed", lambda *_: self.typed())
        self.search.connect("activate", lambda *_: self.ask())
        self.search.connect("stop-search", lambda entry: (entry.set_text(""), self.finder.close(), self.list.grab_focus()))
        title = box(space=6)
        add(title, mark(label("AI-modeller", "title", limit=24), "page-name"))
        add(title, label("·  " + T("Utforskaren"), "app-name", limit=16, raw=True))
        self.header = (None, title, self.finder)
        side = box(True, cls="side")
        self.sidebar = add(self, side_panel(side, win=win))
        add(side, button("Hem", win.home, side=True, icon="home"))
        add(side, Gtk.Separator())
        for key, name in ((None, "Alla modeller"), *((key, name) for key, name, _about in models.USES)):
            self.links[key] = add(side, button(name, lambda use=key: self.pick(use), side=True))
        add(side, Gtk.Separator())
        add(side, button("Öppna AI", lambda: launch(win, "klart", "ai"), side=True))
        self.list = mark(Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE), "programs")
        content = box(True, space=4)
        content.set_border_width(design.CONTENT)
        self.about = add(content, label("", "small", raw=True))
        self.about.set_line_wrap(True)
        self.about.set_max_width_chars(70)
        self.about.set_margin_bottom(design.VSPACE)
        self.about.set_margin_start(EDGE)
        add(content, self.list)
        # The store's last row: words that no model here answers to can be asked for elsewhere.
        self.elsewhere = add(content, mark(button("", self.ask, raw=True), "link-row"))
        self.elsewhere.set_no_show_all(True)
        self.elsewhere.set_halign(Gtk.Align.START)
        self.scroller = add(self, scroll(Column(content), Gtk.PolicyType.NEVER), True)
        self.connect("size-allocate", self.layout_controls)
        PAGES.add(self)
        self.connect("destroy", lambda *_: PAGES.discard(self))
        self.trouble = T("Startar lokal AI …")
        self.pick(None)
        self.look()

    # ------------------------------------------------------------ what there is
    def look(self):
        """What Ollama has on the computer. It is started if it has to be."""
        def done(found):
            self.ready, self.trouble, self.here = True, "", {**dict(found), **models.made_here()}
            self.fill()

        def failed(err):
            self.ready, self.trouble, self.here = False, str(err), models.made_here()
            self.fill()

        def work():
            client = ai.Ollama()
            ai.start(client)
            return client.models()
        run_async(work, lambda found: self in PAGES and done(found), lambda err: self in PAGES and failed(err))

    def used(self, key):
        """The modes that answer with this model now."""
        if key in create.KINDS:
            return []
        return [T(ai.MODES[mode][0]) for mode in ("skriva", "samtal", "kod", "bild") if ai.model_for(mode, P, self.advice) == key]

    def pick(self, use):
        self.use = use
        if self.search.get_text():
            self.search.set_text("")
            self.finder.close()
        self.fill()
        self.scroller.get_vadjustment().set_value(0)

    def find(self):
        self.finder.open()

    def typed(self):
        self.found = None
        self.fill()

    def fill(self):
        words = self.search.get_text().strip()
        for key, link in self.links.items():
            mark(link, "current", not words and key == self.use)
        self.about.set_text(self.use not in create.KINDS and self.trouble or (T("Hämta så många du vill och välj i AI-fönstret. Allt körs på den här datorn.")
                                             if self.use is None or words else
                                             T(next(about for key, _title, about in models.USES if key == self.use))))
        for old in self.list.get_children():
            old.destroy()
        groups = models.groups(None if words else self.use, self.here, self.hardware.ram_gb, self.advised)
        groups = [(name, [model for model in found if not words or models.matches(model, words)]) for name, found in groups]
        known = {model.key for model in models.MODELS}
        others = [models.other(name, size / ai.GB) for name, size in self.here.items() if name not in known]
        others = [model for model in others if not words or models.matches(model, words)]
        if others and self.use is None:
            groups = [("På datorn", dict(groups).get("På datorn", []) + others), *(g for g in groups if g[0] != "På datorn")]
        if self.found:
            groups.append(("Från Hugging Face", self.found))
        for name, found in groups:
            for number, model in enumerate(found):
                row = Row(self, model, model.key in self.here)
                if number == 0:
                    head = label(name, "section")
                    head.set_margin_start(EDGE)
                    head.set_margin_top(16)
                    row.heading = head
                self.list.add(row)
        self.list.set_header_func(lambda row, _before: row.set_header(getattr(row, "heading", None)))
        self.elsewhere.set_visible(bool(words) and self.found is None)
        self.elsewhere.set_sensitive(not self.asking)
        self.elsewhere.set_label(T("Söker på Hugging Face …") if self.asking else
                                 T("Sök efter ”{words}” på Hugging Face", words=words))
        if words and self.found == [] and not self.list.get_children():
            self.about.set_text(T("Ingen modell som ryms i datorns minne heter så."))

    def fetched(self, name):
        """One of them moved on, came or stopped."""
        for row in self.list.get_children():
            if row.model.key == name:
                row.update()
        if name not in FETCHING.now:
            self.look()

    # ------------------------------------------------------------ Hugging Face
    def ask(self):
        """The words typed go to Hugging Face, and nothing else. Only what fits this computer comes back."""
        words = self.search.get_text().strip()
        if not words or self.asking:
            return
        self.asking = True
        self.fill()

        def done(found):
            self.asking = False
            if self in PAGES and self.search.get_text().strip() == words:
                self.found = [models.from_hf(item) for item in found]
                self.fill()

        def failed(err):
            self.asking = False
            if self in PAGES:
                self.fill()
                self.about.set_text(T("Hugging Face svarar inte: {err}", err=err))
        run_async(lambda: hf.search(words, self.hardware.ram_gb), done, failed)

    # ------------------------------------------------------------ fetched and removed
    def fetch(self, model):
        free = ai.read_hardware().free_gb
        if model.size + 1 > free:
            message(self.win, T("{name} tar {size}, men bara {free} är ledigt.", name=T(model.name), size=ai.size_text(model.size),
                                free=ai.size_text(free)))
            return
        if not model.fits(self.hardware.ram_gb) and not message(
                self.win, T("{name} behöver minst {n} GB minne. Den blir mycket långsam här, eller startar inte. Hämta ändå?",
                            name=T(model.name), n=model.memory), True):
            return
        FETCHING.start(model.key)

    def remove(self, model):
        if message(self.win, T("Ta bort {name}? Den kan hämtas igen senare.", name=T(model.name)), True):
            run_async(lambda: SHOP.delete(model.key), lambda _none: self.look(), lambda err: message(self.win, str(err)))

    def layout_controls(self, _, area):
        narrow = area.width < 560
        if self.sidebar.get_visible() == narrow:
            self.sidebar.set_visible(not narrow)
            GLib.idle_add(self.queue_resize)
