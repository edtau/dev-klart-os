"""Ström: what it can do. Shown in Sök's panel (searchwindow.Panel.offer), and by klart in fuzzel when
no desktop answers. What closes the programs is asked about once more, with Avbryt first. Vänteläge
is not: everything is still there when the computer wakes. No GTK here."""

CHOICES = (("Vänteläge", ("systemctl", "suspend")), ("Logga ut", ("klart", "logout")),
           ("Starta om", ("systemctl", "reboot")), ("Stäng av", ("systemctl", "poweroff")))
AGAIN = 120  # Seconds that a window which would not close is remembered: asked for again, it ends anyway.


def asks(command):
    return command[-1] != "suspend"


def options(act):
    """(what is chosen, what it does, whether it asks first) for the panel; act(command) does it."""
    return [(title, lambda c=command: act(c), asks(command)) for title, command in CHOICES]
