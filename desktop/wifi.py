"""Wi-Fi for Inställningar → Nätverk, through NetworkManager's own nmcli: the networks in reach,
connecting, and forgetting one. No GTK here: commands, parsing and the steps, so it can be tested
anywhere. It replaces nmtui in a terminal for the common case; nm-connection-editor stays for the
details (VPN, fixed addresses).

A password never goes on a command line, where every user of the computer could read it in the
list of processes: a new network is added without it, and nmcli reads it from its standard input
(passwd-file /dev/stdin) when it brings the network up. NetworkManager keeps it, as nmtui does.
"""
from dataclasses import dataclass
import subprocess

WAIT = 30  # Seconds nmcli waits for a network to come up, as nmtui.
PSK = "802-11-wireless-security.psk"
WIRELESS = "802-11-wireless"


@dataclass(frozen=True)
class Network:
    ssid: str
    signal: int  # Per cent.
    secure: bool
    active: bool = False
    known: bool = False


def fields(line):
    """One line of nmcli -t: fields split at :, where a : or \\ in a value comes as \\: or \\\\."""
    out, now, escaped = [], [], False
    for char in line:
        if escaped:
            now.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            out.append("".join(now))
            now = []
        else:
            now.append(char)
    out.append("".join(now))
    return out


def parse_networks(text, known=()):
    """nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY device wifi list, as one Network per name: the one
    in use first, then the strongest. A hidden network (no name) is left out: it is joined in
    nm-connection-editor, by its name."""
    best = {}
    for line in text.splitlines():
        parts = fields(line)
        if len(parts) < 4 or not parts[1]:
            continue
        in_use, ssid, signal, security = parts[:4]
        try:
            strength = max(0, min(100, int(signal)))
        except ValueError:
            strength = 0
        found = Network(ssid, strength, security not in ("", "--"), in_use.strip() == "*", ssid in known)
        before = best.get(ssid)  # One line per access point: the one in use, else the strongest.
        if before is None or (found.active, found.signal) > (before.active, before.signal):
            best[ssid] = found
    return sorted(best.values(), key=lambda n: (not n.active, -n.signal, n.ssid.casefold()))


def parse_known(text):
    """The names of saved Wi-Fi connections, from nmcli -t -f NAME,TYPE connection show."""
    names = set()
    for line in text.splitlines():
        parts = fields(line)
        if len(parts) >= 2 and parts[1] == WIRELESS and parts[0]:
            names.add(parts[0])
    return names


def bars(signal):
    """The strength at a glance, as nmcli draws it: ▂▄▆█ with the weak part dimmed by the caller."""
    return sum(signal >= limit for limit in (5, 30, 55, 80))


def _run(run, command, **kwargs):
    try:
        return run(command, capture_output=True, text=True, timeout=kwargs.pop("timeout", 10), **kwargs)
    except (OSError, subprocess.SubprocessError):
        return None


def available(run=subprocess.run):
    """'wifi' when there is a Wi-Fi device, 'none' when there is none, 'off' when its radio is
    off, None when NetworkManager does not answer (then the page says so, nothing more)."""
    devices = _run(run, ["nmcli", "-t", "-f", "TYPE", "device"])
    if devices is None or devices.returncode != 0:
        return None
    if "wifi" not in devices.stdout.split():
        return "none"
    radio = _run(run, ["nmcli", "radio", "wifi"])
    return "off" if radio is not None and radio.stdout.strip() == "disabled" else "wifi"


def networks(run=subprocess.run, rescan="auto"):
    """The networks in reach now, with which of them are saved. [] when nmcli cannot say."""
    saved = _run(run, ["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"])
    found = _run(run, ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list",
                       "--rescan", rescan], timeout=20)
    if found is None or found.returncode != 0:
        return []
    return parse_networks(found.stdout, parse_known(saved.stdout) if saved and saved.returncode == 0 else ())


def radio(on, run=subprocess.run):
    done = _run(run, ["nmcli", "radio", "wifi", "on" if on else "off"])
    return done is not None and done.returncode == 0


def connect(network, password=None, run=subprocess.run):
    """Join a network: (True, "") or (False, nmcli's own words). A saved network comes up as it
    is. A new secured one is added without its password, which nmcli then reads from stdin; if
    it does not come up (a wrong password), the new connection is removed again, so a mistyped
    password is never kept."""
    if network.known:
        done = _run(run, ["nmcli", "-w", str(WAIT), "connection", "up", "id", network.ssid], timeout=WAIT + 10)
        return _result(done)
    if not network.secure:
        done = _run(run, ["nmcli", "-w", str(WAIT), "device", "wifi", "connect", network.ssid], timeout=WAIT + 10)
        return _result(done)
    if not password:
        return False, ""
    added = _run(run, ["nmcli", "connection", "add", "type", "wifi", "con-name", network.ssid,
                       "ssid", network.ssid, "wifi-sec.key-mgmt", "wpa-psk"])
    ok, said = _result(added)
    if not ok:
        return ok, said
    done = _run(run, ["nmcli", "-w", str(WAIT), "connection", "up", "id", network.ssid, "passwd-file", "/dev/stdin"],
                input=f"{PSK}:{password}\n", timeout=WAIT + 10)
    ok, said = _result(done)
    if not ok:
        _run(run, ["nmcli", "connection", "delete", "id", network.ssid])
    return ok, said


def forget(network, run=subprocess.run):
    """Remove a saved network: KLART no longer joins it by itself."""
    return _result(_run(run, ["nmcli", "connection", "delete", "id", network.ssid]))


def _result(done):
    if done is None:
        return False, ""
    if done.returncode == 0:
        return True, ""
    # nmcli's own explanation, without its "Error: " prefix; never the input, which held the password.
    words = (done.stderr or done.stdout or "").strip().splitlines()
    return False, (words[-1].removeprefix("Error: ").strip() if words else "")
