"""A QR code for a short text, as rows of True and False: the address a phone is to open. No GTK, nothing to install.

Byte mode with error correction M, versions 1 to 6 (up to 106 letters), after ISO/IEC 18004.
"""
# version: (words of data in each block, words of correction for a block)
BLOCKS = {1: ((16,), 10), 2: ((28,), 16), 3: ((44,), 26), 4: ((32, 32), 18), 5: ((43, 43), 24), 6: ((27, 27, 27, 27), 16)}
EXP, LOG = [0] * 512, [0] * 256
_value = 1
for _n in range(255):
    EXP[_n] = EXP[_n + 255] = _value
    LOG[_value] = _n
    _value = _value << 1 ^ (0x11d if _value & 128 else 0)


def times(a, b):
    return EXP[LOG[a] + LOG[b]] if a and b else 0


def correction(data, size):
    generator = [1]
    for n in range(size):
        longer = [*generator, 0]
        for at, factor in enumerate(generator):
            longer[at + 1] ^= times(factor, EXP[n])
        generator = longer
    rest = [*data, *[0] * size]
    for at in range(len(data)):
        factor = rest[at]
        for n, part in enumerate(generator):
            rest[at + n] ^= times(part, factor)
    return rest[len(data):]


def words(text):
    """(version, every word in the order it is laid)."""
    data = text.encode()
    version = next((v for v, (blocks, _size) in BLOCKS.items() if len(data) + 2 <= sum(blocks)), None)
    if version is None:
        raise ValueError("too long for a small QR code")
    blocks, size = BLOCKS[version]
    bits = "0100" + f"{len(data):08b}" + "".join(f"{byte:08b}" for byte in data) + "0000"
    room = sum(blocks) * 8
    bits = bits[:room]
    bits += "0" * (-len(bits) % 8)
    full = [int(bits[n:n + 8], 2) for n in range(0, len(bits), 8)]
    full += [(0xec, 0x11)[n % 2] for n in range(sum(blocks) - len(full))]
    parts, at = [], 0
    for length in blocks:
        parts.append(full[at:at + length])
        at += length
    checks = [correction(part, size) for part in parts]
    return version, [part[n] for n in range(max(blocks)) for part in parts if n < len(part)] + [check[n] for n in range(size) for check in checks]


MASKS = (lambda r, c: (r + c) % 2, lambda r, c: r % 2, lambda r, c: c % 3, lambda r, c: (r + c) % 3, lambda r, c: (r // 2 + c // 3) % 2,
         lambda r, c: r * c % 2 + r * c % 3, lambda r, c: (r * c % 2 + r * c % 3) % 2, lambda r, c: ((r + c) % 2 + r * c % 3) % 2)


def fixed(version):
    """(the squares that are always there, the same grid with None where there is room)."""
    size = 17 + 4 * version
    grid = [[None] * size for _ in range(size)]
    for top, left in ((0, 0), (0, size - 7), (size - 7, 0)):
        for r in range(-1, 8):
            for c in range(-1, 8):
                if 0 <= top + r < size and 0 <= left + c < size:
                    ring = max(abs(r - 3), abs(c - 3))
                    grid[top + r][left + c] = ring != 2 and ring != 4
    for n in range(8, size - 8):
        grid[6][n] = grid[n][6] = n % 2 == 0
    if version > 1:
        middle = size - 7
        for r in range(-2, 3):
            for c in range(-2, 3):
                grid[middle + r][middle + c] = max(abs(r), abs(c)) != 1
    grid[size - 8][8] = True
    return grid


def formatted(grid, mask):
    """What says which mask it is, twice."""
    size, bits = len(grid), 0b00 << 3 | mask  # 00 is M.
    rest = bits << 10
    for n in range(4, -1, -1):
        if rest >> n + 10 & 1:
            rest ^= 0x537 << n
    bits = (bits << 10 | rest) ^ 0x5412
    for n in range(15):
        on = bool(bits >> n & 1)
        grid[n if n < 6 else n + 1 if n < 8 else size - 15 + n][8] = on
        grid[8][size - 1 - n if n < 8 else 15 - n if n < 9 else 14 - n] = on


def faults(grid):
    """How hard it is to read: long runs, full squares, what looks like a corner, and too much of one colour."""
    size, points = len(grid), 0
    for lines in (grid, list(zip(*grid))):
        for line in lines:
            run, text = 1, "".join("1" if on else "0" for on in line)
            for one, two in zip(line, [*line[1:], None]):
                if one == two:
                    run += 1
                    continue
                points += run - 2 if run >= 5 else 0
                run = 1
            points += 40 * sum(text[n:n + 11] in ("10111010000", "00001011101") for n in range(size - 10))
    points += 3 * sum(grid[r][c] == grid[r][c + 1] == grid[r + 1][c] == grid[r + 1][c + 1] for r in range(size - 1) for c in range(size - 1))
    dark = sum(map(sum, grid)) * 100 / size ** 2
    return points + 10 * int(abs(dark - 50) / 5)


def code(text):
    """[[True for a dark square]], without the white edge it is to have around it."""
    version, laid = words(text)
    bits = [byte >> n & 1 for byte in laid for n in range(7, -1, -1)]
    empty = fixed(version)
    size = len(empty)
    formatted(empty, 0)
    free, c, up = [], size - 1, True
    while c > 0:
        c -= c == 6
        for r in (range(size - 1, -1, -1) if up else range(size)):
            free += [(r, column) for column in (c, c - 1) if empty[r][column] is None]
        c, up = c - 2, not up
    best = None
    for number, mask in enumerate(MASKS):
        grid = [row[:] for row in empty]
        for n, (r, column) in enumerate(free):
            grid[r][column] = bool((bits[n] if n < len(bits) else 0) ^ (not mask(r, column)))
        formatted(grid, number)
        score = faults(grid)
        if best is None or score < best[0]:
            best = score, grid
    return best[1]
