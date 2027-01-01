"""The drums KLART can play: a beat for each way of playing, in a quiet, a usual and a full form, with fills.

A bar is sixteen steps (twelve in 3/4 and 6/8). In a row x is a stroke, X a hard one, o a soft one, g one that is
hardly heard and a dot nothing. compose.py plays them in new songs and under someone's own. No GTK here.
"""
KICK, RIM, SNARE, CLAP, LOW, HAT, PEDAL, OPEN, MID, CRASH, HIGH, RIDE, TAMBOURINE, COWBELL, CRASH2, SHAKER = (
    36, 37, 38, 39, 45, 42, 44, 46, 47, 49, 50, 51, 54, 56, 57, 70)
FORCE = {"X": 114, "x": 96, "o": 74, "g": 42}
EIGHTHS, SIXTEENTHS, QUARTERS = "x.o.x.o.x.o.x.o.", "xgogxgogxgogxgog", "x...x...x...x..."

# name: (how the eighths fall, whether the kick may follow the bass, the usual bars, the full bars)
# "rak" straight, "triol" swung as in jazz and shuffle, "släpig" late sixteenths as in hip hop.
BEATS = {
    "pop": ("rak", True,
            ({KICK: "x.......x.x.....", SNARE: "....x.......x...", HAT: EIGHTHS},
             {KICK: "x.....o.x.......", SNARE: "....x.......x...", HAT: EIGHTHS}),
            ({KICK: "X.....x.x.x.....", SNARE: "....X.......X...", HAT: "x.x.x.x.x.x.x...", OPEN: "..............x.", TAMBOURINE: "....o.......o..."},
             {KICK: "X.....x.x.x...x.", SNARE: "....X.......X...", HAT: "x.x.x.x.x.x.x.x."})),
    "rock": ("rak", True,
             ({KICK: "x.......x.x.....", SNARE: "....X.......X...", HAT: EIGHTHS},
              {KICK: "x.x.....x.x.....", SNARE: "....X.......X...", HAT: EIGHTHS}),
             ({KICK: "X.x...x.X.x.....", SNARE: "....X.......X...", RIDE: "x.x.x.x.x.x.x.x."},
              {KICK: "X.x...x.X.x...x.", SNARE: "....X.......X..g", RIDE: "x.x.x.x.x.x.x.x."})),
    "punk": ("rak", False,
             ({KICK: "x...x.x.x...x.x.", SNARE: "..X...X...X...X.", HAT: "x.x.x.x.x.x.x.x."},),
             ({KICK: "X...x.x.X...x.x.", SNARE: "..X...X...X...X.", CRASH: "x...............", OPEN: "..x.x.x.x.x.x.x."},)),
    "metal": ("rak", True,
              ({KICK: "X.xxx.xxX.xxx.xx", SNARE: "....X.......X...", HAT: QUARTERS},),
              ({KICK: "xxxxxxxxxxxxxxxx", SNARE: "....X.......X...", RIDE: "X...X...X...X..."},
               {KICK: "xxxxxxxxxxxxxxxx", SNARE: "....X.......X.X.", RIDE: "X...X...X...X..."})),
    "ballad": ("rak", False,
               ({KICK: "x.........x.....", RIM: "........x.......", HAT: "o.g.o.g.o.g.o.g."},
                {KICK: "x.....o...x.....", RIM: "........x.......", HAT: "o.g.o.g.o.g.o.g."}),
               ({KICK: "x.........x.....", SNARE: "........X.......", RIDE: "x.o.x.o.x.o.x.o."},
                {KICK: "x.....x...x.....", SNARE: "........X......g", RIDE: "x.o.x.o.x.o.x.o."})),
    "house": ("rak", False,
              ({KICK: "x...x...x...x...", OPEN: "..o...o...o...o.", SHAKER: SIXTEENTHS.replace("x", "o")},),
              ({KICK: "X...X...X...X...", CLAP: "....X.......X...", OPEN: "..x...x...x...x.", HAT: SIXTEENTHS},
               {KICK: "X...X...X...X...", CLAP: "....X.......X..o", OPEN: "..x...x...x...x.", HAT: SIXTEENTHS})),
    "synt": ("rak", False,
             ({KICK: "x...x...x...x...", SNARE: "....x.......x...", HAT: "o.o.o.o.o.o.o.o."},),
             ({KICK: "X...x...X...x...", SNARE: "....X.......X...", HAT: SIXTEENTHS, OPEN: "..............x."},
              {KICK: "X...x...X...x.x.", SNARE: "....X.......X...", HAT: SIXTEENTHS})),
    "hiphop": ("släpig", False,
               ({KICK: "x......x..x.....", SNARE: "....x.......x...", HAT: EIGHTHS},
                {KICK: "x......x..x....o", SNARE: "....x.......x...", HAT: "x.o.x.o.x.ogx.o."}),
               ({KICK: "X.....xx..x.....", SNARE: "....X.......X...", HAT: "xgogxgogxgogxgog"},
                {KICK: "X.....xx..x...x.", SNARE: "....X.......X..g", HAT: "xgogxgogxgogxgo.", OPEN: "...............o"})),
    "funk": ("rak", True,
             ({KICK: "x.x.....o.x.....", SNARE: "....x..g.g..x...", HAT: SIXTEENTHS},
              {KICK: "x.x....x..x.....", SNARE: "....x..g.g..x..g", HAT: SIXTEENTHS}),
             ({KICK: "X.x....x..x..x..", SNARE: "....X..g.g..X..g", HAT: "xoxoxoxoxoxoxo..", OPEN: "..............x."},
              {KICK: "X.x....x.xx.....", SNARE: "....X..g.g.gX..g", HAT: "xoxoxoxoxoxoxoxo"})),
    "disco": ("rak", False,
              ({KICK: "x...x...x...x...", SNARE: "....x.......x...", HAT: "x...x...x...x...", OPEN: "..o...o...o...o."},),
              ({KICK: "X...X...X...X...", SNARE: "....X.......X...", HAT: "xx.xxx.xxx.xxx.x", OPEN: "..x...x...x...x."},)),
    "jazz": ("triol", False,
             ({RIDE: "x...x.o.x...x.o.", PEDAL: "....x.......x...", KICK: "g...g...g...g..."},
              {RIDE: "x...x.o.x...x.o.", PEDAL: "....x.......x...", KICK: "g...g...g...g...", SNARE: "..........g....."}),
             ({RIDE: "x...x.x.x...x.x.", PEDAL: "....x.......x...", KICK: "o...g...g...g.o.", SNARE: "......g...o....."},
              {RIDE: "x...x.x.x...x.x.", PEDAL: "....x.......x...", KICK: "o...g.o.g...g...", SNARE: "..o.......g...o."})),
    "blues": ("triol", False,
              ({KICK: "x.......x.......", SNARE: "....x.......x...", HAT: EIGHTHS},
               {KICK: "x.....o.x.......", SNARE: "....x.......x...", HAT: EIGHTHS}),
              ({KICK: "X.....x.x.......", SNARE: "....X.......X...", RIDE: EIGHTHS},
               {KICK: "X.....x.x.....x.", SNARE: "....X.......X.g.", RIDE: EIGHTHS})),
    "reggae": ("triol", False,
               ({KICK: "........x.......", RIM: "........x.......", HAT: "o.x.o.x.o.x.o.x."},),
               ({KICK: "........X.......", SNARE: "........X.......", HAT: "o.x.o.x.o.x.o...", OPEN: "..............o."},
                {KICK: "........X.......", SNARE: "........X.....g.", HAT: "o.x.o.x.o.x.o.x."})),
    "country": ("rak", False,
                ({KICK: "x.......x.......", SNARE: "g.ggo.ggg.ggo.gg"},),
                ({KICK: "X...o...X...o...", SNARE: "g.ggX.ggg.ggX.gg", TAMBOURINE: "..o...o...o...o."},)),
    "latin": ("rak", False,
              ({KICK: "x..ox..ox..ox..o", RIM: "x..x..x...x..x..", SHAKER: "ogogogogogogogog"},),
              ({KICK: "x..xx..xx..xx..x", RIM: "x..x..x...x..x..", HAT: "xoxoxoxoxoxoxoxo", OPEN: "..............o."},)),
    "dans": ("rak", False,
             ({KICK: "x.......x.......", SNARE: "....o.......o...", HAT: "x.x.x.x.x.x.x.x."},),
             ({KICK: "X...o...X...o...", SNARE: "....X.......X...", HAT: "x.x.x.x.x.x.x.x.", TAMBOURINE: "....o.......o..."},)),
    "film": ("rak", False,
             ({LOW: "x.......o.....o."},),
             ({LOW: "X..x..x.X..x..x.", KICK: "X.......X.......", SNARE: "............o.oo"},)),
    "chip": ("rak", False,
             ({KICK: "x...x...x...x...", SNARE: "....x.......x...", HAT: "..x...x...x...x."},),
             ({KICK: "X.x.x...X.x.x...", SNARE: "....X.......X...", HAT: "x.x.x.x.x.x.x.x."},
              {KICK: "X.x.x...X.x.x...", SNARE: "....X.......X.xx", HAT: "x.x.x.x.x.x....."})),
}
# Bars of twelve: three beats to a waltz, two to 6/8.
THREE = (({KICK: "x...........", RIM: "....o...o...", HAT: "o...o...o..."},),
         ({KICK: "X...........", SNARE: "....x...x...", HAT: "x.o.x.o.x.o."}, {KICK: "X.......x...", SNARE: "....x...x...", HAT: "x.o.x.o.x.o."}))
SIX = (({KICK: "x...........", RIM: "......x.....", HAT: "x.o.o.x.o.o."},),
       ({KICK: "X.........x.", SNARE: "......X.....", RIDE: "x.o.o.x.o.o."}, {KICK: "X...x.....x.", SNARE: "......X.....", RIDE: "x.o.o.x.o.o."}))
# The end of a bar before something new, in its last steps.
FILLS = (({SNARE: "x.xX"}, {SNARE: "x.", HIGH: "..x.", LOW: "...x"}),
         ({SNARE: "x.xx....", HIGH: "....xx..", LOW: "......xX"}, {SNARE: "o.o.x.xX"}, {SNARE: "x..x..x.", KICK: ".xx.xx.x"}),
         ({SNARE: "xxxx............", HIGH: "....xxxx........", MID: "........xxxx....", LOW: "............xxxX"},
          {SNARE: "o.o.o.o.oooxxxxX", KICK: "x...x...x...x..."}))
SOFT = {"jazz", "ballad", "latin", "film", "reggae"}  # No rolling over the toms here.


def feel(beat):
    return BEATS[beat][0]


def follows(beat):
    """Whether the kick may go with the bass."""
    return BEATS[beat][1]


def rows(beat, level, steps, bar):
    """The rows of one bar: {drum: row}, as long as the bar."""
    full = level >= 3
    if steps == 12:
        kinds = (SIX if beat == "six" else THREE)[full]
        return dict(kinds[bar % len(kinds)])
    if steps in (6, 18, 24):  # 3/8, 9/8 and 12/8: beats of three eighths, and the kick and the snare take turns.
        beats = steps // 6
        return {KICK: "".join(("X" if full else "x") + "....." if n % 2 == 0 else "......" for n in range(beats)), HAT: "x.o.o." * beats,
                SNARE if full else RIM: "".join("x....." if n % 2 else "......" for n in range(beats))}
    kinds = BEATS[beat if beat in BEATS else "pop"][3 if full else 2]
    found = kinds[bar % len(kinds)]
    if steps == 16:
        return dict(found)
    if steps == 8:  # 2/4: half a bar at a time.
        return {drum: row[8 * (bar % 2):][:8] for drum, row in found.items()}
    # 5/4, 7/8 and the rest: a whole bar and the beginning of another.
    return {drum: (row * (steps // 16 + 1))[:steps] for drum, row in found.items()}


def bar(beat, level, steps=16, number=0, fill=0, crash=False, kicks=(), rng=None):
    """One bar: [(step, drum, velocity), ...]. level 1 is hardly more than time being kept, 2 usual, 3 full.
    fill is the steps at the end that lead on, kicks where the bass strikes."""
    if level <= 0:
        return []
    found = rows(beat, level, steps, number)
    if level == 1:
        keeps = next((drum for drum in (HAT, RIDE, SHAKER, RIM, LOW, SNARE) if drum in found), None)
        found = {drum: row for drum, row in found.items() if drum == keeps or drum == KICK}
        if KICK in found:
            found[KICK] = found[KICK][0] + "." * (steps - 1)
    if kicks and follows(beat) and level > 1 and steps == 16:
        snare = found.get(SNARE, "." * steps)
        more = [step for step in kicks if 0 <= step < steps and snare[step] in ".g"][:5]
        if more:
            found[KICK] = "".join("x" if step in more or step == 0 and found[KICK][0] != "." else "." for step in range(steps))
    out = []
    until = steps - fill
    for drum, row in found.items():
        out += [(step, drum, FORCE[mark]) for step, mark in enumerate(row) if mark in FORCE and step < until]
    if fill:
        ends = FILLS[0 if fill <= 4 else 1 if fill <= 8 else 2]
        chosen = ends[rng.randrange(len(ends)) if rng else 0]
        out += [(until + step, drum, FORCE[mark]) for drum, row in chosen.items() for step, mark in enumerate(row[:fill])
                if mark in FORCE]
    if crash:
        out = [item for item in out if item[0] or item[1] not in (HAT, RIDE, OPEN)] + [(0, CRASH, 108)]
        if not any(step == 0 and drum == KICK for step, drum, _force in out):
            out.append((0, KICK, 100))
    if level == 1:
        out = [(step, drum, force * 3 // 4) for step, drum, force in out]
    if rng:  # No one strikes twice alike. The time is exact: the programs it is taken to expect that.
        out = [(step, drum, max(20, min(127, force + rng.randint(-6, 6)))) for step, drum, force in out]
    return sorted(out)


def fall(step, feel_):
    """Where a sixteenth falls, in sixteenths: straight, or held back."""
    whole, rest = divmod(step, 4)
    places = {"triol": (0, 4 / 3, 8 / 3, 10 / 3), "släpig": (0, 1.18, 2, 3.18)}.get(feel_, (0, 1, 2, 3))
    return whole * 4 + places[int(rest)] + (rest - int(rest))
