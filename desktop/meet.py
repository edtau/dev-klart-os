"""Samma bord: two texts that were one, made one again. No GTK, no network and no files here.

Written on two computers while they were apart, a page has changed in two ways. Both changes are kept: a sentence
added here and one struck there do not meet each other at all. Only when the very same words of the very same
sentence were changed in both places can no machine know which is right. Then the latest stands, and the other is
told of, so that it can be laid under the page as a layer (rings.py) and brought back with Enter.

Whichever computer does this, and in whichever order, the same page comes out.
"""
from difflib import SequenceMatcher
import re

UNIT = re.compile(r"\n|[ \t]+|[^\n]*?[.!?…]+[\"”’»)]*(?=\s|$)|[^\n]+")  # A sentence, the space after it, or a new line.
WORD = re.compile(r"\s+|\w+|[^\w\s]")


def units(text):
    return UNIT.findall(text)


def keys(parts):
    """What to compare by. A space or a new line is the one after its own sentence: there are thousands of them,
    and looking each up among all the others would take seconds in a long chapter."""
    out, last, count = [], "", 0
    for part in parts:
        if part.isspace():
            count += 1
            out.append((part, last, count))
        else:
            last, count = part, 0
            out.append(part)
    return out


def opcodes(one, two):
    return [step for step in SequenceMatcher(None, keys(one), keys(two), False).get_opcodes() if step[0] != "equal"]


def steps(base, other):
    """[(start, end in base, what stands there instead)] for everything that differs."""
    return [(a, b, other[c:d]) for _what, a, b, c, d in opcodes(base, other)]


def regions(one, two, touching=False):
    """The changes of both, those that meet each other together: [(start, end, [of one], [of two])]. touching: two
    that stand side by side meet too, as words in a sentence do."""
    left, right, out = list(one), list(two), []
    while left or right:
        first = min((side[0] for side in (left, right) if side), key=lambda step: (step[0], step[1]))
        start, end, mine, theirs = first[0], first[1], [], []
        grown = True
        while grown:
            grown = False
            for side, taken in ((left, mine), (right, theirs)):
                # Touching counts when both are at the very same place, and not when one only ends where another begins.
                while side and side[0][0] <= end and (side[0][0] < end or touching or side[0][0] == start and (side[0][1] == end or not taken)):
                    if side[0][0] == end and end > start and side[0][0] != start and not touching:
                        break
                    step = side.pop(0)
                    taken.append(step)
                    end, grown = max(end, step[1]), True
        out.append((start, end, mine, theirs))
    return out


def changed(base, start, end, taken):
    """What base[start:end] is with these changes."""
    out, at = [], start
    for a, b, new in taken:
        out += base[at:a] + new
        at = b
    return out + base[at:end]


def merge(base, mine, theirs, mine_last=True, split=units):
    """(the text both become, [what gave way]). mine_last: mine was written last, and stands where they differ."""
    if mine == theirs or theirs == base:
        return mine, []
    if mine == base:
        return theirs, []
    old, one, two = split(base), split(mine), split(theirs)
    out, lost, at = [], [], 0
    for start, end, left, right in regions(steps(old, one), steps(old, two), split is not units):
        out += old[at:start]
        at = end
        here, there = changed(old, start, end, left), changed(old, start, end, right)
        if not right or here == there:
            out += here
        elif not left:
            out += there
        elif start == end and split is units:  # Both put something in at the same place: both stay, in an order that is the same everywhere.
            out += sum(([part] if isinstance(part, str) else part for part in sorted((here, there))), []) if here != there else here
        elif split is units and here and there:  # The same sentence: word by word, where that can be done.
            text, gone = merge("".join(old[start:end]), "".join(here), "".join(there), mine_last, WORD.findall)
            if gone:
                text, gone = "".join(here if mine_last else there), ["".join(there if mine_last else here)]
            out.append(text)
            lost += [words.strip() for words in gone if words.strip()]
        else:
            out += here if mine_last else there
            lost.append("".join(there if mine_last else here))
    return "".join(out + old[at:]), lost


def common(one, two):
    """What two texts that never met can be taken to come from: the sentences they share, in order."""
    a, b = units(one), units(two)
    return "".join("".join(a[block.a:block.a + block.size]) for block in SequenceMatcher(None, keys(a), keys(b), False).get_matching_blocks())


def edits(old, new):
    """[(start, end, text)] that turn old into new, from the end, so that none moves another (notesapp)."""
    return [(a, b, new[c:d]) for what, a, b, c, d in reversed(SequenceMatcher(None, old, new, False).get_opcodes()) if what != "equal"] \
        if len(old) + len(new) < 4000 else _by_unit(old, new)


def _by_unit(old, new):
    a, b = units(old), units(new)
    at_a, at_b = [0], [0]
    for parts, at in ((a, at_a), (b, at_b)):
        for part in parts:
            at.append(at[-1] + len(part))
    return [(at_a[i], at_a[j], new[at_b[k]:at_b[n]]) for _what, i, j, k, n in reversed(opcodes(a, b))]


def moved(place, changes):
    """Where a cursor is after the edits."""
    for start, end, text in changes:
        if end <= place:
            place += len(text) - (end - start)
        elif start < place:
            place = start + min(len(text), place - start)
    return place
