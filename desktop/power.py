"""Ström: what it can do. Shown in Sök's panel (searchwindow.Panel.offer), and by klart in fuzzel when
no desktop answers. Every choice is asked about once more, with Avbryt first. No GTK here."""

CHOICES = (("Vänteläge", ("systemctl", "suspend")), ("Logga ut", ("klart", "logout")),
           ("Starta om", ("systemctl", "reboot")), ("Stäng av", ("systemctl", "poweroff")))


def options(act):
    """(what is chosen, what it does, whether it asks first) for the panel; act(command) does it."""
    return [(title, lambda c=command: act(c), True) for title, command in CHOICES]
