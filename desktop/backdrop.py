"""The desktop itself: what a right-click on it offers, and how its picture fills a screen.

KLART draws the background (ui.Backdrop) instead of swaybg, which takes no clicks: a right-click
on the desktop opens this menu, in Wayfire and Labwc alike. Labwc's own menu on Super + Escape
(etc/xdg/labwc/menu.xml) has the same entries, in the same order.
"""

# (label, command) in order; None is a little space, never a line. Labels are Swedish, shown
# through T(). Ström holds Vänteläge, Logga ut, Starta om and Stäng av (klart power).
MENU = (
    ("Sök …", ("klart", "search")),
    ("Utforskaren", ("klart", "files")),
    ("Program", ("klart", "apps")),
    ("Terminal", ("klart", "terminal")),
    ("Anteckningar", ("klart", "notes")),
    ("Snabbanteckning", ("klart", "scratch")),
    ("AI", ("klart", "ai")),
    ("Inställningar", ("klart", "settings")),
    None,
    ("Byt bakgrund …", ("klart", "settings", "Skrivbord", "Bakgrund")),
    ("Kortkommandon", ("klart", "shortcuts")),
    ("Kom igång", ("klart", "welcome")),
    None,
    ("Lås", ("klart", "lock")),
    ("Ström …", ("klart", "power")),
)


def cover(width, height, screen_width, screen_height):
    """The size to scale a picture to so that it fills the screen, cut evenly at the sides or at
    the top and bottom (swaybg's "fill"), and where to put it: (width, height, x, y)."""
    if width <= 0 or height <= 0:
        return screen_width, screen_height, 0, 0
    scale = max(screen_width / width, screen_height / height)
    wide, tall = max(1, round(width * scale)), max(1, round(height * scale))
    return wide, tall, (screen_width - wide) // 2, (screen_height - tall) // 2
