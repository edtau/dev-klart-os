"""Installera KLART OS: the plan and every command, without GTK and without running anything.

The window (installerapp.py) asks the questions. klart-install, as root, checks the plan
again and runs the steps listed here. KLART takes the whole disk:

    1 MiB  BIOS boot   so GRUB starts on old computers
    512 MiB EFI        so GRUB starts on UEFI computers, also with the disk in another one
    rest   ext4 KLART  the system, the home folder and a 2 GiB swap file

The system is a copy of the live image's squashfs, the same files the live session runs,
with the live-only packages removed afterwards. Debian's own installer stays on the boot
menu for everything this does not do: keeping Windows, encryption, own partitions.
"""
from dataclasses import dataclass
import json
from pathlib import Path
import re
import unicodedata
import lang
from lang import T

MIN_GB = 16
TARGET = "/mnt/klart-target"
ZONE_TABS = ("/usr/share/zoneinfo/zone.tab", "/usr/share/zoneinfo/zone1970.tab")
SQUASHFS = "live/filesystem.squashfs"
GROUPS = ("sudo", "audio", "video", "plugdev", "netdev", "bluetooth", "lpadmin", "scanner", "users")
RESERVED = {"root", "daemon", "bin", "sys", "sync", "games", "man", "lp", "mail", "news", "uucp",
            "proxy", "www-data", "backup", "list", "irc", "nobody", "messagebus", "polkitd",
            "avahi", "sshd", "user", "admin", "klart", "systemd-network", "systemd-timesync"}
KEYBOARDS = (("se", "Svenskt"), ("no", "Norskt"), ("dk", "Danskt"), ("fi", "Finskt"),
             ("us", "Engelskt (USA)"), ("gb", "Engelskt (Storbritannien)"), ("de", "Tyskt"))
# The installed system's locale for every language KLART has (lang.py): Svenska, English, …
LANGUAGES = tuple((lang.info(code)["#locale"], name) for code, name in lang.LANGUAGES)
CODE_OF = {lang.info(code)["#locale"]: code for code, _name in lang.LANGUAGES}
SECURE_BOOT = "/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
TYPES = {"bios": "21686148-6449-6E6F-744E-656564454649",
         "efi": "C12A7328-F81F-11D2-BA4B-00A0C93EC93B",
         "linux": "0FC63DAF-8483-4772-8E79-3D69D8477DE4"}
FILESYSTEMS = {"ntfs": "Windows", "vfat": "FAT", "exfat": "exFAT", "ext4": "Linux", "ext3": "Linux",
               "btrfs": "Linux", "xfs": "Linux", "apfs": "macOS", "hfsplus": "macOS",
               "crypto_LUKS": "krypterad", "swap": "växlingsutrymme"}


# ---------------------------------------------------------------------------- disks
@dataclass
class Disk:
    path: str
    size: int
    model: str
    removable: bool
    contents: list   # One short description per partition, such as "Windows 120 GB".
    reason: str      # Why it cannot be chosen, or "".

    @property
    def label(self):
        kind = T("USB-disk") if self.removable else T("Disk")
        model = f" · {self.model}" if self.model else ""
        return f"{kind} {gb(self.size)}{model}  ({self.path})"


def gb(size):
    value = size / 1000 ** 3
    return f"{value:.0f} GB" if value >= 10 else f"{value:.1f} GB".replace(".", ",")


def disks(listing, live_device=None):
    """Whole disks from `lsblk -J -b -o NAME,PATH,TYPE,SIZE,MODEL,RM,RO,FSTYPE,LABEL,MOUNTPOINTS`.

    The live USB stick and anything too small or read-only is listed with the reason, so the
    user sees why their disk is missing instead of wondering.
    """
    found = []
    for device in json.loads(listing).get("blockdevices", []):
        if device.get("type") != "disk" or device.get("name", "").startswith(("loop", "zram", "sr", "ram")):
            continue
        parts, contents, paths = device.get("children") or [], [], {device.get("path")}
        for part in parts:
            paths.add(part.get("path"))
            kind = T(FILESYSTEMS.get(part.get("fstype") or "", ""))
            label = (part.get("label") or "").strip()
            if kind or label:
                contents.append(" ".join(x for x in (label or kind, gb(int(part.get("size") or 0))) if x))
        size = int(device.get("size") or 0)
        reason = ""
        if live_device and live_device in paths:
            reason = T("KLART OS startar från den här")
        elif device.get("ro") in (True, "1", 1):
            reason = T("Skrivskyddad")
        elif size < MIN_GB * 1000 ** 3:
            reason = T("Mindre än {n} GB", n=MIN_GB)
        found.append(Disk(device["path"], size, " ".join((device.get("model") or "").split()),
                          device.get("rm") in (True, "1", 1), contents, reason))
    return sorted(found, key=lambda d: (bool(d.reason), d.removable, d.path))


def partition(disk, number):
    """/dev/sda + 3 = /dev/sda3, /dev/nvme0n1 + 3 = /dev/nvme0n1p3."""
    return f"{disk}p{number}" if disk[-1].isdigit() else f"{disk}{number}"


def secure_boot(read=lambda p: Path(p).read_bytes()):
    try:
        data = read(SECURE_BOOT)
    except OSError:
        return False
    return len(data) >= 5 and data[4] == 1


# ---------------------------------------------------------------------------- the person
def username_from(name):
    """'Åsa Öberg' -> 'asa'. A suggestion the user can change."""
    first = (name.split() or [""])[0]
    plain = unicodedata.normalize("NFKD", first).encode("ascii", "ignore").decode().lower()
    plain = re.sub(r"[^a-z0-9-]", "", plain).lstrip("-0123456789")
    return plain[:32]


def check_username(user):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,31}", user or ""):
        return T("Användarnamnet får bara ha små bokstäver a–z, siffror och bindestreck, och börja med en bokstav.")
    if user in RESERVED or user.startswith("systemd-"):
        return T("Användarnamnet {user} används redan av systemet. Välj ett annat.", user=user)
    return ""


def check_hostname(name):
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?", name or ""):
        return T("Datorns namn får ha små bokstäver a–z, siffror och bindestreck.")
    return ""


def check_password(password, again):
    if len(password) < 6:
        return T("Lösenordet behöver minst 6 tecken.")
    if password != again:
        return T("Lösenorden är inte lika.")
    return ""


def hostname_from(user):
    return f"klart-{user}"[:63] if user else "klart"


# ---------------------------------------------------------------------------- the plan
@dataclass
class Plan:
    disk: str
    full_name: str
    user: str
    hostname: str
    timezone: str
    keyboard: str
    locale: str
    password: str = ""
    password_hash: str = ""


def plan_from(data, zones=None):
    """Check every answer again on the root side. ValueError carries a message for the user."""
    try:
        plan = Plan(disk=data["disk"], full_name=data.get("full_name", ""), user=data["user"],
                    hostname=data["hostname"], timezone=data.get("timezone", "Europe/Stockholm"),
                    keyboard=data.get("keyboard", "se"), locale=data.get("locale", "sv_SE.UTF-8"),
                    password=data.get("password", ""), password_hash=data.get("password_hash", ""))
    except (KeyError, TypeError) as err:
        raise ValueError(T("Svar saknas: {error}", error=err)) from err
    if data.get("confirm") != plan.disk:
        raise ValueError(T("Raderingen av disken är inte bekräftad."))
    if not re.fullmatch(r"/dev/[a-z0-9]+", plan.disk):
        raise ValueError(T("Okänd disk."))
    for message in (check_username(plan.user), check_hostname(plan.hostname)):
        if message:
            raise ValueError(message)
    if plan.password_hash:
        if not re.fullmatch(r"\$(6|y|7)\$[!-~]+", plan.password_hash):
            raise ValueError(T("Okänt lösenordsformat."))
    elif check_password(plan.password, plan.password):
        raise ValueError(check_password(plan.password, plan.password))
    if any(c in plan.full_name for c in ":,\n\0"):
        raise ValueError(T("Namnet får inte innehålla kolon eller komma."))
    if plan.keyboard not in dict(KEYBOARDS) or plan.locale not in dict(LANGUAGES):
        raise ValueError(T("Okänt tangentbord eller språk."))
    if not re.fullmatch(r"[A-Za-z_]+(/[A-Za-z0-9_+-]+){1,2}|UTC", plan.timezone) or (
            zones is not None and plan.timezone not in zones):
        raise ValueError(T("Okänd tidszon."))
    return plan


def read_zones(read=lambda p: Path(p).read_text(encoding="utf-8")):
    text = ""
    for path in ZONE_TABS:
        try:
            text += read(path) + "\n"
        except OSError:
            pass
    return zones(text) or ["Europe/Stockholm"]


def zones(tab_text):
    """Time zones from zone.tab and zone1970.tab, sorted. zone.tab keeps one per country, such
    as Europe/Stockholm, which zone1970.tab folds into Europe/Berlin."""
    found = set()
    for line in tab_text.splitlines():
        if line and not line.startswith("#"):
            parts = line.split("\t")
            if len(parts) >= 3:
                found.add(parts[2])
    return sorted(found)


# ---------------------------------------------------------------------------- files written
def sfdisk_script():
    return (f"label: gpt\n"
            f"size=1MiB, type={TYPES['bios']}, name=\"BIOS\"\n"
            f"size=512MiB, type={TYPES['efi']}, name=\"EFI\"\n"
            f"type={TYPES['linux']}, name=\"KLART\"\n")


def fstab(root_uuid, efi_uuid):
    return (f"# KLART OS, written by the installer.\n"
            f"UUID={root_uuid}  /          ext4  errors=remount-ro  0  1\n"
            f"UUID={efi_uuid}  /boot/efi  vfat  umask=0077         0  1\n"
            f"/swapfile  none  swap  sw  0  0\n")


def hosts(hostname):
    return f"127.0.0.1\tlocalhost\n127.0.1.1\t{hostname}\n::1\tlocalhost ip6-localhost ip6-loopback\n"


def keyboard_file(layout):
    return f'XKBMODEL="pc105"\nXKBLAYOUT="{layout}"\nXKBVARIANT=""\nXKBOPTIONS=""\nBACKSPACE="guess"\n'


# KLART takes the whole disk, so the menu would only ever list KLART: it stays hidden and the
# computer starts after one second. Esc (or Shift) during that second shows it. The image's own
# grub.d/klart.cfg, which keeps the menu visible for Debian's installer and a second system, is
# replaced with this, since grub.d is read after /etc/default/grub.
MENU = "GRUB_TIMEOUT=1\nGRUB_TIMEOUT_STYLE=hidden\n"
MENU_FILE = ("# KLART OS, written by the installer: only KLART is on this disk. Esc or Shift during\n"
             "# the first second shows the menu.\n" + MENU)


def grub_defaults(options=""):
    return ('GRUB_DEFAULT=0\n' + MENU + 'GRUB_DISTRIBUTOR="KLART OS"\n'
            f'GRUB_CMDLINE_LINUX_DEFAULT="quiet"\nGRUB_CMDLINE_LINUX="{options}"\n')


def console_options(cmdline):
    """A serial console the live system was started with stays, as Debian's installer does."""
    return " ".join(token for token in cmdline.split()
                    if re.fullmatch(r"console=(tty[0-9]*|ttyS[0-9]+)(,[0-9]+[a-z0-9]*)?", token))


SOURCES = """Types: deb
URIs: https://deb.debian.org/debian
Suites: trixie trixie-updates
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg

Types: deb
URIs: https://security.debian.org/debian-security
Suites: trixie-security
Components: main contrib non-free non-free-firmware
Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg
"""


# ---------------------------------------------------------------------------- the steps
def steps(plan, uefi, medium="/run/live/medium", target=TARGET, remove=(), boot_options=""):
    """(title, share of the bar, actions). An action is a command list, or a tuple:

    ("write", path, text, mode)   a file in the new system
    ("sfdisk", disk)              the partition table, from sfdisk_script() on stdin
    ("copy", command)             the squashfs copy, which reports percent
    ("uuid", name, device)        remember a filesystem UUID
    ("fstab",)                    /etc/fstab from the remembered UUIDs
    ("account",)                  the user, with the password on stdin only
    """
    disk, t = plan.disk, target
    efi, root = partition(disk, 2), partition(disk, 3)
    chroot = ["chroot", t]
    locale_line = plan.locale.replace(".UTF-8", ".UTF-8 UTF-8")
    lang_short = plan.locale.split("_")[0]
    # The start parts come from the ISO's own package pool, the one Debian's installer uses.
    # In the live system they would make Debian's installer fail on BIOS computers.
    grub = [["mkdir", "-p", t + MEDIUM_IN_TARGET],
            ["mount", "--bind", medium, t + MEDIUM_IN_TARGET],
            chroot + ["sh", "-c", BOOT_PARTS],
            ["umount", t + MEDIUM_IN_TARGET],
            ["rmdir", t + MEDIUM_IN_TARGET],
            chroot + ["grub-install", "--target=i386-pc", disk],
            chroot + ["grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi",
                      "--removable", "--no-nvram"]]
    if uefi:
        grub.append(chroot + ["grub-install", "--target=x86_64-efi", "--efi-directory=/boot/efi",
                              "--bootloader-id=klart"])
    grub.append(chroot + ["update-grub"])
    # dpkg, not apt: exactly these packages go, or the step fails. apt would also take whatever
    # depends on them without asking.
    purge = [chroot + ["dpkg", "--purge", *remove]] if remove else []
    return [
        ("Förbereder disken", 3, [
            ["wipefs", "-a", "-f", disk],
            ("sfdisk", disk),
            ["udevadm", "settle"],
        ]),
        ("Formaterar", 3, [
            ["mkfs.vfat", "-F", "32", "-n", "EFI", efi],
            ["mkfs.ext4", "-F", "-q", "-L", "KLART", root],
            ("uuid", "root", root),
            ("uuid", "efi", efi),
            ["mkdir", "-p", t],
            ["mount", root, t],
            ["mkdir", "-p", t + "/boot/efi"],
            ["mount", efi, t + "/boot/efi"],
        ]),
        ("Kopierar KLART OS", 70, [
            ("copy", ["unsquashfs", "-f", "-percentage", "-d", t, f"{medium}/{SQUASHFS}"]),
        ]),
        ("Ställer in systemet", 3, [
            ("fstab",),
            ("write", "/etc/hostname", plan.hostname + "\n", 0o644),
            ("write", "/etc/hosts", hosts(plan.hostname), 0o644),
            ("write", "/etc/default/locale", f"LANG={plan.locale}\nLANGUAGE={lang_short}\n", 0o644),
            ("write", "/etc/locale.gen", f"{locale_line}\nen_US.UTF-8 UTF-8\n", 0o644),
            ("write", "/etc/default/keyboard", keyboard_file(plan.keyboard), 0o644),
            ("write", "/etc/timezone", plan.timezone + "\n", 0o644),
            ("write", "/etc/default/grub", grub_defaults(boot_options), 0o644),
            ("write", "/etc/default/grub.d/klart.cfg", MENU_FILE, 0o644),
            ("write", "/etc/apt/sources.list.d/debian.sources", SOURCES, 0o644),
            ("write", "/etc/machine-id", "", 0o444),
            # Another language than Swedish chosen here: KLART itself speaks it from the first
            # login, not only the programs. The account below gets it from /etc/skel.
            *([("write", "/etc/skel/.config/klart/preferences.json",
                json.dumps({"language": CODE_OF[plan.locale]}) + "\n", 0o644)]
              if CODE_OF.get(plan.locale, "sv") != "sv" else []),
            ["ln", "-sf", f"/usr/share/zoneinfo/{plan.timezone}", t + "/etc/localtime"],
            ["rm", "-f", t + "/etc/apt/sources.list"],
            ["fallocate", "-l", "2G", t + "/swapfile"],
            ["chmod", "600", t + "/swapfile"],
            ["mkswap", "-q", t + "/swapfile"],
            ["mount", "--bind", "/dev", t + "/dev"],
            ["mount", "--bind", "/dev/pts", t + "/dev/pts"],
            ["mount", "-t", "proc", "proc", t + "/proc"],
            ["mount", "--rbind", "/sys", t + "/sys"],
            ["mount", "-t", "tmpfs", "tmpfs", t + "/run"],
            chroot + ["locale-gen"],
        ]),
        ("Tar bort livesystemets delar", 6, purge),
        ("Skapar ditt konto", 2, [
            ("account",),
            chroot + ["passwd", "-l", "root"],
        ]),
        ("Gör startfilen", 7, [
            chroot + ["sh", "-c", INITRAMFS],
        ]),
        ("Installerar startmenyn", 5, grub),
        ("Avslutar", 1, [
            ["sync"],
        ]),
    ]


def account_commands(plan, groups, target=TARGET):
    """useradd with the groups the new system has, then the password, which goes on stdin."""
    chroot = ["chroot", target]
    useradd = chroot + ["useradd", "-m", "-s", "/bin/bash", "-c", plan.full_name or plan.user]
    present = [g for g in GROUPS if g in groups]
    if present:
        useradd += ["-G", ",".join(present)]
    useradd.append(plan.user)
    if plan.password_hash:
        return [(useradd, None), (chroot + ["usermod", "-p", plan.password_hash, plan.user], None)]
    return [(useradd, None), (chroot + ["chpasswd"], f"{plan.user}:{plan.password}\n")]


def percent(line):
    """unsquashfs -percentage prints one number per line."""
    line = line.strip()
    return int(line) if line.isdigit() and int(line) <= 100 else None


# Live-only packages that an installed KLART still needs to start and to take new kernels.
KEEP = frozenset({"grub-pc-bin", "grub-efi-amd64-bin", "grub2-common", "efibootmgr"})
MEDIUM_IN_TARGET = "/mnt/klart-medium"
# grub-efi-amd64-bin needs grub-efi-amd64-unsigned of the same version in trixie.
# apt picks what the new system lacks among these and keeps what it already has.
POOL_DEBS = ("grub-common", "grub2-common", "grub-pc-bin", "grub-efi-amd64-unsigned", "grub-efi-amd64-bin",
             "efibootmgr", "libefiboot1t64", "libefivar1t64", "libfuse3-4", "gettext-base")
# Runs inside the new system. Absolute paths, which apt needs. The newest .deb of each name in the pool; no network. apt (not dpkg)
# so that dependencies are solved among these files and what is already installed.
BOOT_PARTS = (
    "set -e; debs=; "
    "for name in " + " ".join(POOL_DEBS) + "; do "
    "deb=$(find " + MEDIUM_IN_TARGET + "/pool -name \"${name}_*_amd64.deb\" | sed 's/_amd64[.]deb$//' | sort -V | tail -n 1); "
    "deb=${deb:+${deb}_amd64.deb}; "
    "if [ -n \"$deb\" ]; then debs=\"$debs $deb\"; fi; done; "
    "for name in grub2-common grub-pc-bin grub-efi-amd64-unsigned grub-efi-amd64-bin; do "
    "case \"$debs\" in *\"/${name}_\"*) ;; *) echo \"$name saknas på skivan\" >&2; exit 1;; esac; done; "
    # dpkg with every file at once: they depend on each other. apt refused local files here.
    "DEBIAN_FRONTEND=noninteractive dpkg -i --skip-same-version $debs"
)


# The new system gets a start file (initrd) made for it, without the live system's parts. Every
# kernel in /boot gets its own with -c -t, which also replaces the copy from the image.
# live-tools replaces update-initramfs with a script that does nothing while the computer runs
# from the USB stick, which the new system's chroot still looks like (/proc/cmdline says
# boot=live), so Debian's own is called while it is diverted. Before, the step did nothing and the
# installed computer kept the live system's start file, with live-boot's parts in it.
INITRAMFS = ("set -e; u=update-initramfs; "
             "if [ -x /usr/sbin/update-initramfs.orig.initramfs-tools ]; then u=/usr/sbin/update-initramfs.orig.initramfs-tools; fi; "
             "for kernel in /boot/vmlinuz-*; do v=${kernel#/boot/vmlinuz-}; "
             "[ -d \"/lib/modules/$v\" ] || continue; "
             "\"$u\" -c -t -k \"$v\"; done; "
             "ls /boot/initrd.img-* > /dev/null")


# The live system's own parts, which an installed KLART must not keep: live-boot in the start file
# would look for a live medium at every start. KLART's build makes no filesystem.packages-remove
# (that list comes with Debian's installer), so KLART names them itself and adds any list there is.
LIVE_PACKAGES = ("live-boot", "live-boot-doc", "live-boot-initramfs-tools", "live-config", "live-config-doc",
                 "live-config-systemd", "live-tools")


def removable_packages(text, installed):
    """The live system's packages that are installed, and any that live-build lists for removal."""
    listed = [name.strip() for name in text.split() if re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", name.strip())]
    wanted = list(dict.fromkeys([*LIVE_PACKAGES, *listed]))
    return [name for name in wanted if name in installed and name not in KEEP]
