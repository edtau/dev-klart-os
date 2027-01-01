"""Graphics cards and NPUs for the local AI: what the computer has, whether Ollama can use it, and
how fast each answers. Ollama in KLART runs on the processor or, through Vulkan, on the graphics
card; it cannot use an NPU. GTK-free, so it is tested without a screen."""
from dataclasses import dataclass
import os
from pathlib import Path

from lang import T
import xdg

PCI_IDS = Path("/usr/share/misc/pci.ids")
MAKERS = {"0x10de": "NVIDIA", "0x1002": "AMD", "0x8086": "Intel"}
# Kernel drivers with a Vulkan driver on KLART (Mesa: ANV and HASVK, RADV, NVK; or NVIDIA's own).
VULKAN = {"i915", "xe", "amdgpu", "nouveau", "nvidia"}
NPUS = {"intel_vpu": "Intel AI Boost", "amdxdna": "AMD Ryzen AI"}
GB = 1024 ** 3
QUESTION = "Skriv fem svenska städer, en per rad."  # Short and the same each time.


@dataclass
class Card:
    maker: str
    name: str
    driver: str
    vram_gb: float = None
    vulkan: bool = False


@dataclass
class Npu:
    name: str
    driver: str


def _driver(device):
    try:
        return (device / "driver").resolve().name
    except OSError:
        return ""


def pci_name(vendor, device, ids=PCI_IDS):
    """The card's name from pci.ids, the part in brackets when there is one: "Iris Xe Graphics",
    "Radeon RX 6600/6600 XT/6600M". None when the file or the card is not there."""
    vendor, device = vendor.lower().removeprefix("0x"), device.lower().removeprefix("0x")
    try:
        lines = ids.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    inside = False
    for line in lines:
        if not line or line.startswith("#"):
            continue
        if not line.startswith("\t"):
            if inside:
                return None
            inside = line[:4].lower() == vendor
        elif inside and not line.startswith("\t\t") and line[1:5].lower() == device:
            name = line[5:].strip()
            if "[" in name and "]" in name:
                name = name[name.index("[") + 1:name.rindex("]")]
            return name if len(name) <= 60 else name[:60].rsplit(" ", 1)[0] + " …"
    return None


def cards(sysfs=Path("/sys"), ids=PCI_IDS):
    found = []
    for card in sorted((sysfs / "class/drm").glob("card[0-9]")):
        device = card / "device"
        try:
            vendor = (device / "vendor").read_text().strip()
            model = (device / "device").read_text().strip()
        except OSError:
            continue
        maker = MAKERS.get(vendor, T("Annan"))
        vram = None
        try:
            vram = round(int((device / "mem_info_vram_total").read_text()) / GB, 1)  # amdgpu only
        except (OSError, ValueError):
            pass
        driver = _driver(device)
        name = pci_name(vendor, model, ids) or maker
        found.append(Card(maker, name if name.startswith(maker) else f"{maker} {name}", driver, vram,
                          driver in VULKAN))
    return found


def npus(sysfs=Path("/sys")):
    """NPUs the kernel knows: /sys/class/accel with the intel_vpu or amdxdna driver."""
    found = []
    for accel in sorted((sysfs / "class/accel").glob("accel[0-9]*")):
        driver = _driver(accel / "device")
        if driver in NPUS:
            found.append(Npu(NPUS[driver], driver))
    return found


def card_text(card, used=None, faster=None):
    """The row in Inställningar → AI: name, Vulkan, and whether the AI uses it."""
    parts = [card.name + (f" · {card.vram_gb:.0f} GB".replace(".", ",") if card.vram_gb else "")]
    if not card.vulkan:
        parts.append(T("utan Vulkan · används inte"))
    elif used is True:
        parts.append(T("Vulkan · används"))
    elif used is False:
        parts.append(T("Vulkan · används inte") + " · " + T("processorn är snabbare") if faster == "processor" else
                     T("ritar skärmen, men AI:n kan inte använda det"))
    else:
        parts.append(T("Vulkan · mät för att se om AI blir snabbare"))
    return " · ".join(parts)


def npu_text(npu):
    return T("{name} hittad · Ollama kan inte använda den än", name=npu.name)


def rate_text(rate):
    if rate is None:
        return "–"
    import lang
    number = f"{rate:.0f}" if rate >= 10 else f"{rate:.1f}"
    return T("{n} token/s", n=lang.point(number))


def measure(client, model, graphics=True):
    """The same short answer from the processor and, when the computer has a Vulkan card, from
    the graphics card: {"processor": tokens a second, "grafik": tokens a second or None, "used":
    True when Ollama really put the model in video memory}. Raises what the client raises."""
    messages = [{"role": "user", "content": QUESTION}]
    result = {"processor": None, "grafik": None, "used": None}
    if graphics:
        client.chat(model, messages, gpu=True, limit=48)
        where = client.where(model)
        result["used"] = where not in (None, "processor")
        if result["used"]:
            result["grafik"] = client.speed
    client.chat(model, messages, gpu=False, limit=48)
    result["processor"] = client.speed
    return result


def choose(result):
    """auto (Ollama uses the graphics card) when it was clearly faster, off otherwise."""
    cpu, gpu = result.get("processor"), result.get("grafik")
    return "auto" if gpu and (not cpu or gpu > cpu * 1.1) else "off"


def summary(result):
    """processor 6 token/s · grafik 21 token/s · grafik väljs"""
    parts = [T("processor") + " " + rate_text(result.get("processor"))]
    if result.get("used") is not None:
        parts.append(T("grafik") + " " + (rate_text(result["grafik"]) if result.get("used")
                                         else T("kunde inte användas")))
    parts.append(T("grafik väljs") if choose(result) == "auto" else T("processorn väljs"))
    return " · ".join(parts)


def summary_path(env=os.environ, home=None):
    return xdg.cache(env, home) / "klart" / "ai-matning.txt"


def save_summary(text, env=os.environ, home=None, names=""):
    """The last Mät, for Datorns hälsa's report: which one was faster on this computer, and with which cards (names)."""
    path = summary_path(env, home)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + "\n" + names + "\n", encoding="utf-8")
    except OSError:
        pass


def names(cards):
    return ", ".join(card.name for card in cards)


def last_choice(cards, env=os.environ, home=None):
    """(used, faster) for card_text, from the last Mät, while the computer has the same cards: what it found then
    does not change, so Inställningar does not ask for it again."""
    try:
        said, *more = summary_path(env, home).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return None, None
    if any(more) and more[0] != names(cards):
        return None, None
    if "kunde inte användas" in said or "could not be used" in said:
        return False, None
    if "processorn väljs" in said or "processor chosen" in said:
        return False, "processor"
    return (True, None) if "grafik väljs" in said or "graphics chosen" in said else (None, None)


def last_summary(env=os.environ, home=None):
    try:
        return summary_path(env, home).read_text(encoding="utf-8").partition("\n")[0].strip() or None
    except OSError:
        return None

