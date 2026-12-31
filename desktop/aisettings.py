"""Inställningar → AI: what this computer has, which models KLART picks, and the downloads."""
# widgets first: it selects GTK 3 before gi loads it.
from widgets import T, P, add, box, button, label, launch, message, run_async
from gi.repository import Gtk, GLib, Pango
import accel
import ai
import lang

AUTO = "auto"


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
    # the computer has, and what the AI can use, below it.
    page.section("Modeller")
    states = {}
    for mode, key, title in (("skriva", "ai_text", "Skriva och bilder"), ("kod", "ai_code", "Kod")):
        choice = Gtk.ComboBoxText()
        for cell in choice.get_cells():  # Narrow windows must not scroll sideways.
            cell.set_property("ellipsize", Pango.EllipsizeMode.END)
            cell.set_property("width-chars", 16)
        choice.get_accessible().set_name(T("Modell för") + " " + T(title))
        recommended = advice.text if mode == "skriva" else advice.code
        choice.append(AUTO, T("{name} (rekommenderad)", name=recommended))
        family = "qwen2.5-coder" if mode == "kod" else "qwen3.5"
        for name, size in ai.SIZES.items():
            if name.startswith(family + ":") and name != recommended:
                choice.append(name, f"{name} · {ai.size_text(size)}")
        current = P[key]
        if current and current != recommended and not choice.set_active_id(current):
            choice.append(current, current)
        choice.set_active_id(current if current and current != recommended else AUTO)
        choice.connect("changed", lambda c, k=key: change(page, k, c.get_active_id()))
        page.row(title, choice)
        state = states[mode] = add(page.content, box(space=8, cls="note"))
        state.text = add(state, label("Kontrollerar …", "small"), True)
        state.text.set_line_wrap(True)
        state.text.set_max_width_chars(30)
        # Hämta only once Ollama has answered that the model is missing, the bar only while it
        # comes: neither is an empty line before that. show_all() on the page leaves them be.
        state.action = add(state, button("Hämta", lambda m=mode: download(page, client, m, states)))
        state.action.set_no_show_all(True)
        state.bar = add(state, Gtk.ProgressBar(valign=Gtk.Align.CENTER))
        state.bar.set_size_request(120, -1)
        state.bar.set_no_show_all(True)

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

    # What has been fetched, with Ta bort: its heading too comes only when there is something (show).
    page.downloaded = add(page.content, box(True, space=4))
    page.content.show_all()
    if getattr(page, "searching", False):
        return  # Sök in Inställningar builds every section: no Ollama for that.
    run_async(lambda: (ai.start(client), client.models())[1],
              lambda models: show(page, client, states, models),
              lambda err: unavailable(states, err))


def unavailable(states, err):
    """Ollama is missing or did not start: say so, with no Hämta, which needs Ollama to work."""
    for state, text in zip(states.values(), (str(err), "")):  # Said once, not under each model.
        state.text.set_text(text)
        state.set_visible(bool(text))
        state.action.hide()
        state.bar.hide()


def graphics(page, client, advice):
    """Each graphics card with Vulkan and whether the AI uses it, each NPU, and Mät, which
    asks the same short question on the processor and the graphics card and keeps the faster."""
    found, chips = accel.cards(), accel.npus()
    page.ai_cards = []
    for card in found:
        text = label(accel.card_text(card), "small", raw=True)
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
        accel.save_summary(accel.summary(result))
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


def change(page, key, value):
    page.win.app.change(**{key: "" if value == AUTO else value})


def show(page, client, states, models):
    if page.current != "AI":
        return
    advice = ai.recommend(ai.read_hardware())
    have = {name for name, _ in models}
    for mode, state in states.items():
        name = ai.model_for(mode, P, advice)
        if name in have or name + ":latest" in have:
            state.text.set_text(T("{name} är hämtad", name=name))
            state.action.hide()
        else:
            size = ai.SIZES.get(name)
            state.text.set_text(T("{name} är inte hämtad", name=name) + (f" · {ai.size_text(size)}" if size else ""))
            state.action.show()
    for old in page.downloaded.get_children():
        old.destroy()
    if models:
        add(page.downloaded, label("Hämtade modeller", "section")).set_tooltip_text("~/.ollama")
    for name, size in models:
        row = add(page.downloaded, box(space=10, cls="setting"))
        add(row, label(name, limit=24), True)
        add(row, label(ai.size_text(size / ai.GB), "small"))
        add(row, button("Ta bort", lambda n=name: remove(page, client, states, n)))
    page.downloaded.show_all()


def download(page, client, mode, states):
    state = states[mode]
    name = ai.model_for(mode, P, ai.recommend(ai.read_hardware()))
    state.action.set_sensitive(False)
    state.bar.show()

    def progress(done, total, status):
        GLib.idle_add(state.bar.set_fraction, done / total if total else 0)
        GLib.idle_add(state.text.set_text, T("Hämtar {name} · {status}", name=name, status=status))
    run_async(lambda: (client.pull(name, progress), client.models())[1],
              lambda models: (state.bar.hide(), state.action.set_sensitive(True), show(page, client, states, models)),
              lambda err: (state.text.set_text(str(err)), state.action.set_sensitive(True)))


def remove(page, client, states, name):
    if message(page.win, T("Ta bort {name}? Den kan hämtas igen senare.", name=name), True):
        run_async(lambda: (client.delete(name), client.models())[1],
                  lambda models: show(page, client, states, models),
                  lambda err: message(page.win, str(err)))
