"""Inställningar → AI: which model answers in each mode, and what this computer has. The store is modelspage.py."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, P, add, box, button, label, launch, run_async
from gi.repository import Gtk, Pango
import accel
import ai
import lang
import models

AUTO = "auto"
USES = (("skriva", "Skriva"), ("samtal", "Samtal"), ("kod", "Kod"), ("bild", "Bilder"))


def note(page, text):
    item = add(page.content, label(text, "small"))
    item.set_line_wrap(True)
    item.set_max_width_chars(52)
    return item


def fill(page):
    """page is the Settings tab. Rows are built now; model state arrives when Ollama answers."""
    hw = ai.read_hardware()
    advice = ai.recommend(hw)
    client = ai.Ollama()
    note(page, "Allt körs på den här datorn. Ingenting skickas till internet, utom när du hämtar en modell.")
    page.link_row("Öppna AI · Super + A", lambda: launch(page.win, "klart", "ai"))

    # The choice first, so it is seen without scrolling in a window on a 1280 × 720 screen; what
    # the computer has, and what the AI can use, below it. Hämta and Ta bort are in the store.
    page.section("Modeller")
    choices = {}
    for mode, title in USES:
        choice = choices[mode] = Gtk.ComboBoxText()
        for cell in choice.get_cells():  # Narrow windows must not scroll sideways.
            cell.set_property("ellipsize", Pango.EllipsizeMode.END)
            cell.set_property("width-chars", 16)
        choice.get_accessible().set_name(T("Modell för") + " " + T(title))
        offer(choice, mode, advice, ())
        choice.connect("changed", lambda c, m=mode: change(page, m, c.get_active_id()))
        page.row(title, choice).words += " " + T("modell").casefold()
    page.link_row("Hämta och ta bort modeller", lambda: page.win.link("models"))
    page.ai_trouble = note(page, "")
    page.ai_trouble.set_no_show_all(True)

    page.section("Den här datorn")
    # One line of what decides the choice above: the level, and what it was read from.
    has = [T(advice.tier), T("{size} minne", size=lang.decimal(hw.ram_gb) + " GB"), T("{n} kärnor", n=hw.cores), *(() if hw.avx2 else (T("utan AVX2"),)),
           T("{size} ledigt", size=ai.size_text(hw.free_gb))]
    level = label(" · ".join(has), "small", raw=True)
    level.set_line_wrap(True)
    level.set_max_width_chars(48)
    level.set_xalign(1)
    page.row("Nivå", level)
    for text in advice.notes:
        note(page, text)
    if ai.live_session():
        note(page, "Livesystem: modeller hamnar i arbetsminnet och försvinner vid omstart.")
    graphics(page, client, advice)

    page.content.show_all()
    if getattr(page, "searching", False):
        return  # Sök in Inställningar builds every section: no Ollama for that.

    def here(names):
        for mode, choice in choices.items():
            if choice.get_parent() is not None:
                offer(choice, mode, advice, names)

    def failed(err):
        page.ai_trouble.set_text(str(err))
        page.ai_trouble.show()
    run_async(lambda: (ai.start(client), [name for name, _size in client.models()])[1], here, failed)


def offer(choice, mode, advice, here):
    """KLART's own choice first, then what is on the computer and can do it, and always the one chosen."""
    own, now = ai.own(mode, P, advice), P[ai.SETTING[mode]]
    choice.remove_all()
    choice.append(AUTO, T("{name} (rekommenderad)" if own in (advice.text, advice.code) else "{name} (samma som Skriva)",
                          name=T(models.title(own))))
    names = [name for name in here if name != own and models.suits(name, mode)]
    if now and now != own and now not in names:
        names.append(now)
    for name in names:
        choice.append(name, T(models.title(name)))
    choice.set_active_id(now if now and now != own else AUTO)


def graphics(page, client, advice):
    """Each graphics card with Vulkan and whether the AI uses it, each NPU, and Mät, which
    asks the same short question on the processor and the graphics card and keeps the faster."""
    found, chips = accel.cards(), accel.npus()
    page.ai_cards, known = [], accel.last_choice(found)
    for card in found:
        text = label(accel.card_text(card, *known), "small", raw=True)
        text.set_line_wrap(True)
        text.set_max_width_chars(34)
        page.row("Grafik", text)
        page.ai_cards.append((card, text))
    for npu in chips:
        text = label(accel.npu_text(npu), "small", raw=True)
        text.set_line_wrap(True)
        text.set_max_width_chars(34)
        page.row("NPU", text)
    usable = any(card.vulkan for card in found)
    if usable:
        switch = Gtk.Switch(active=P["ai_gpu"] != "off")
        switch.get_accessible().set_name(T("Använd grafikkortet"))
        switch.connect("state-set", lambda s, on: not page.win.app.change(ai_gpu="auto" if on else "off"))
        page.row("Använd grafikkortet", switch)
        page.ai_gpu_switch = switch
    row = add(page.content, box(space=10, cls="setting"))
    page.ai_speed = add(row, label("Mät hur fort AI svarar på den här datorn.", "small"), True)
    page.ai_speed.set_line_wrap(True)
    page.ai_speed.set_max_width_chars(40)
    page.ai_measure = add(row, button("Mät", lambda: measure(page, client, advice, usable)))
    if chips:
        note(page, "NPU:er kräver program skrivna för just det chippet, som OpenVINO för Intel och "
                   "Lemonade för AMD. De ingår inte i KLART än.")


def measure(page, client, advice, usable):
    name = ai.model_for("skriva", P, advice)
    page.ai_measure.set_sensitive(False)
    page.ai_speed.set_text(T("Mäter med {name} …", name=name))

    def work():
        if not client.has(name):
            raise ai.Unavailable(T("Hämta {name} först.", name=name))
        return accel.measure(client, name, usable)

    def done(result):
        page.ai_measure.set_sensitive(True)
        page.ai_speed.set_text(accel.summary(result))
        accel.save_summary(accel.summary(result), names=accel.names(accel.cards()))
        choice = accel.choose(result)
        page.win.app.change(ai_gpu=choice)
        if getattr(page, "ai_gpu_switch", None):
            page.ai_gpu_switch.set_active(choice != "off")
        for card, text in page.ai_cards:
            if card.vulkan:
                text.set_text(accel.card_text(card, result.get("used"),
                                              "processor" if result.get("used") and choice == "off" else None))

    def failed(err):
        page.ai_measure.set_sensitive(True)
        page.ai_speed.set_text(str(err))
    run_async(work, done, failed)


def change(page, mode, value):
    chosen = "" if value == AUTO else value
    if value is not None and chosen != P[ai.SETTING[mode]]:  # None while the list is filled again.
        page.win.app.change(**{ai.SETTING[mode]: chosen})
