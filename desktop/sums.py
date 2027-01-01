"""Arket: figures on a page of text that count themselves. No GTK here.

Text, figures, pictures and lines share the same paper. Figures under each other are added up where a line
says so, and a sum can be used again in a sentence:

    Diesel  620 kr
    Mat  980 kr
    Hamnar  340 kr
    Tillsammans =

    Delat på fyra blir det Tillsammans / 4 = var.

What comes after the equals sign is KLART's, and it follows when a figure above it changes. In the file it
is ordinary text, "Tillsammans = 1 940 kr", so the page reads the same in any program and on paper.

Only figures, names of lines above, + - * / ( ) and per cent are understood. Nothing else is ever run.
"""
import re

NUMBER = re.compile(r"(?<![\w.,])[-−]?\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?(?![\w])|(?<![\w.,])[-−]?\d+(?:[.,]\d+)?(?![\w.,]*\d)")
UNIT = re.compile(r"\s?(kr|:-|€|\$|£|euro|dollar|%|[a-zåäö]{1,4}\b)?", re.I)
MONEY = {"kr", "€", "$", "£", ":-", "euro", "dollar"}
LEAD = re.compile(r"\s*(?:[-*]\s+(?:\[[ xX]\]\s+)?|\d+\.\s+|#{1,3}\s+|>\s+)?")
SUMS = ("tillsammans", "summa", "totalt", "total", "sum", "together", "in all")
MEANS = ("snitt", "medel", "medelvärde", "average", "mean")
# ".. = .." that is worked out: a word or a sum before it, and only an answer, or nothing, after it.
ANSWER = re.compile(r"(?P<left>[^=]*?[\w)%\u00a0])\s*=(?P<old>\s*(?:[-−]?[\d \u00a0\u202f]*\d(?:[.,]\d+)?\s?(?:kr|:-|€|\$|£|euro|dollar|%|[a-zåäö]{1,4}\b)?)?)(?P<rest>\s.*|[.,;:!?)].*|)$", re.I)
TOKEN = re.compile(r"\s*(?:(?P<number>[-−]?\d[\d \u00a0\u202f]*(?:[.,]\d+)?)|(?P<sign>[-+*/()×·÷−%])|(?P<name>[^\W\d_](?:[\w ]*\w)?))")


def value(text):
    """"1 940,50" as a number."""
    bare = re.sub(r"[ \u00a0\u202f]", "", text).replace("−", "-")
    return float(bare.replace(",", "."))


def write(number, unit="", point=","):
    """A number as it is written in Swedish: 1 940, 485,50, never 1940.0. Two decimals at the most, and none
    when they are noughts, except in money that is not whole. point: the page's own decimal sign."""
    rounded = round(number + 0.0, 2)
    whole = abs(rounded - round(rounded)) < 1e-9
    text = f"{abs(rounded):,.0f}" if whole else f"{abs(rounded):,.2f}"
    if not whole and unit.casefold() not in MONEY:
        text = text.rstrip("0")
    text = text.replace(",", "\u00a0").replace(".", point)
    return ("−" if rounded < 0 else "") + text + (("" if unit == ":-" else "\u00a0") + unit if unit else "")


def decimal_sign(lines):
    """A page that writes 1.5 and never 1,5 gets its answers the same way."""
    text = "\n".join(lines)
    return "." if re.search(r"\d\.\d", text) and not re.search(r"\d,\d", text) else ","


class Figure:
    """A line that ends in a figure: what it is called, how much, and of what."""
    __slots__ = ("name", "number", "unit")

    def __init__(self, name, number, unit):
        self.name, self.number, self.unit = name, number, unit


def figure(line):
    """The figure a line gives, or None: a name, some space or a colon, and a number that ends it. A sentence
    that happens to end in a year is no figure: the name is at the most four words."""
    bare = line[LEAD.match(line).end():].rstrip()
    found = None
    for found in NUMBER.finditer(bare):
        pass
    if found is None:
        return None
    unit = UNIT.fullmatch(bare[found.end():])
    name = bare[:found.start()].rstrip(" \t:=\u00a0")
    if unit is None or not name or len(name.split()) > 4 or name[-1] in ".,;!?" or any(char.isdigit() for char in name):
        return None
    return Figure(name, value(found.group()), (unit.group(1) or "").strip())


class Wrong(ValueError):
    """Not something that can be worked out: the line is left as it was written."""


def work_out(text, names):
    """The value and unit of "Tillsammans / 4 + 10". names: {name in small letters: Figure}."""
    tokens, at = [], 0
    while at < len(text.rstrip()):
        found = TOKEN.match(text, at)
        if not found or found.end() == at:
            raise Wrong(text)
        kind = found.lastgroup
        token = found.group(kind)
        if kind == "number" and token[0] in "-−" and tokens and tokens[-1][0] in ("number", "name", ")"):
            tokens.append(("-", "-"))  # "5 -3" is a subtraction.
            token = token[1:]
        tokens.append((token if kind == "sign" else kind, token))
        at = found.end()
    place, units = 0, []

    def peek():
        return tokens[place][0] if place < len(tokens) else None

    def take():
        nonlocal place
        place += 1
        return tokens[place - 1]

    def part():
        kind, token = take() if peek() else (None, None)
        if kind == "number":
            number = value(token)
            if peek() == "name" and UNIT.fullmatch(tokens[place][1]) and tokens[place][1].casefold() not in names:
                units.append(take()[1])
            if peek() == "%":
                take()
                return number / 100
            return number
        if kind == "name":
            known = names.get(" ".join(token.casefold().split()))
            if known is None:
                raise Wrong(token)
            units.append(known.unit)
            return known.number
        if kind == "(":
            number = total()
            if not peek() or take()[0] != ")":
                raise Wrong("(")
            return number
        if kind in ("-", "−"):
            return -part()
        raise Wrong(str(token))

    def product():
        number = part()
        while peek() in ("*", "/", "×", "·", "÷"):
            sign, other = take()[0], part()
            if sign in "/÷" and other == 0:
                raise Wrong("0")
            number = number / other if sign in "/÷" else number * other
        return number

    def total():
        number = product()
        while peek() in ("+", "-", "−"):
            number = number + product() if take()[0] == "+" else number - product()
        return number

    answer = total()
    if place != len(tokens) or abs(answer) > 1e15:
        raise Wrong(text)
    return answer, next((unit for unit in units if unit and unit != "%"), "")


def sentence_end(left, names):
    """The end of a sentence that can be worked out: "Delat på fyra blir det Tillsammans / 4" → where it
    begins. The longest that is more than a lone number."""
    words = [found.start() for found in re.finditer(r"[^\s]+", left)]
    for start in words:
        piece = left[start:]
        try:
            number, unit = work_out(piece, names)
        except Wrong:
            continue
        if re.fullmatch(r"\s*[-−]?[\d \u00a0.,]+\s*", piece):
            return None  # "år 1999 =" asks for nothing.
        return start, number, unit
    return None


def worked(lines, fenced=None, known=None):
    """[(line number, the whole line anew)] for the lines whose answer is missing or no longer right. known:
    a set that gets the number of every line that KLART can work out, right or not."""
    changed, names, run, point = [], {}, [], decimal_sign(lines)
    summed = False  # After a sum the next figure begins another one. Summa and Snitt may both follow.
    for n, line in enumerate(lines):
        if fenced and fenced[n] or line.startswith("```"):
            run = []
            continue
        found = ANSWER.fullmatch(line) if "=" in line else None
        answer = None
        if found:
            left = found["left"]
            lead = LEAD.match(left).end()
            word = " ".join(left[lead:].casefold().split())
            if word in SUMS or word in MEANS:
                if run:
                    total = sum(one.number for one in run)
                    unit = next((one.unit for one in run if one.unit), "")
                    answer = (total / len(run) if word in MEANS else total), unit
                    names[word], summed = Figure(word, *answer), True
            else:
                part = sentence_end(left[lead:], names)
                if part:
                    answer = part[1:]
            if answer:
                new = f"{left} = {write(*answer, point=point)}{found['rest']}"
                if known is not None:
                    known.add(n)
                if not same_answer(new, line):
                    changed.append((n, new))
                continue
        one = figure(line)
        if one:
            run, summed = (run if not summed else []), False
            run.append(one)
            names[" ".join(one.name.casefold().split())] = one
        elif line.strip():
            run = []  # Another paragraph: its figures are another sum. An empty line in between is not.
    return changed


def same_answer(new, old):
    """Whether two lines differ only in which kind of space they have."""
    plain = re.compile(r"[\u00a0\u202f]")
    return plain.sub(" ", new).rstrip() == plain.sub(" ", old).rstrip()


def refresh(text, here=None):
    """The page with every answer right, except on the line being written (here)."""
    import notes
    lines = text.split("\n")
    for n, line in worked(lines, notes.fences(lines)):
        if n != here:
            lines[n] = line
    return "\n".join(lines)


def known(lines, fenced=None):
    """The lines whose answer is KLART's own. Any other = is the person's, and is left in peace."""
    found = set()
    if any("=" in line for line in lines):
        worked(lines, fenced, found)
    return found


def here(lines, n, left):
    """What to write after the = that was just typed at the end of left, on line n; None when it asks for
    nothing that can be worked out."""
    import notes
    tried = [*lines[:n], left + "=", *lines[n + 1:]]
    line = dict(worked(tried, notes.fences(tried))).get(n)
    return line[len(left) + 1:] if line else None


def columns(lines):
    """{line number: (where the gap before the figure begins, where it ends)} for figures that stand under
    each other, two or more, and the sum of them: they get a straight right edge (notesapp.align)."""
    out, run, summed = {}, {}, False
    for n, line in enumerate([*lines, "x"]):
        one = figure(line)
        total = ANSWER.fullmatch(line) if "=" in line else None
        if total and total["old"].strip() and " ".join(total["left"][LEAD.match(total["left"]).end():].casefold().split()) in SUMS + MEANS:
            run[n] = len(total["left"]), total.start("old") + len(total["old"]) - len(total["old"].lstrip())
            summed = True
        elif one and not (summed and run):
            found = list(NUMBER.finditer(line))[-1]
            run[n] = found.start() - (len(line[:found.start()]) - len(line[:found.start()].rstrip(" \t"))), found.start()
        elif line.strip():
            if len(run) > 1:
                out.update({at: gap for at, gap in run.items() if gap[1] > gap[0]})
            run, summed = {}, False
    return out


def question(line, answer):
    """(start, end) of what was asked, with its equals sign, which only shows on the line being written. The
    name of a sum stays: "Tillsammans 1 940 kr"."""
    sign = line.rindex("=", 0, answer)
    left = line[:sign].rstrip()
    lead = LEAD.match(left).end()
    if " ".join(left[lead:].casefold().split()) in SUMS + MEANS:
        return sign, answer
    # The sum begins where a sign of it does: the last words before it that are not ordinary text.
    for found in re.finditer(r"\S+", left[lead:]):
        piece = left[lead + found.start():]
        first = piece.split()[0]
        rest = piece[len(first):].lstrip()
        if re.match(r"[-+*/×·÷−]\s", rest) or first[0] == "(" or re.fullmatch(r"[-−]?[\d.,]+%?", first):
            return lead + found.start(), answer
    return sign, answer


def answers(line):
    """(start, end) of the answer KLART wrote in the line, to show that it is its own; None if it has none."""
    found = ANSWER.fullmatch(line) if "=" in line else None
    if not found or not found["old"].strip():
        return None
    start = found.start("old") + len(found["old"]) - len(found["old"].lstrip())
    return start, found.end("old")
