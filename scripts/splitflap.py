#!/usr/bin/env python3
"""Generate assets/splitflap.svg, the animated split-flap board in the profile README.

Edit BOARDS, then run:  python3 scripts/splitflap.py

The SVG is self-contained (CSS animation only, no scripts or external
resources), which is what GitHub requires of an image in a README.
"""

from html import escape
from pathlib import Path

# The size of a real Vestaboard.
COLS, ROWS = 22, 6

# Blank cells kept free around the content on every side, which leaves
# 4 rows of 20 cells for each board.
MARGIN = 1

# The colour flaps on each wheel, as on a real Vestaboard. Use them in text.
COLOURS = {
    "🟥": "#d7372f",
    "🟧": "#f08a24",
    "🟨": "#f5c518",
    "🟩": "#3a9d4a",
    "🟦": "#2f6fdb",
    "🟪": "#7b4bc4",
    "⬜": "#f4f4f0",
}

# The colours for pixel art, one letter each. Add any colour you need.
PAINT = {
    "r": COLOURS["🟥"],
    "o": COLOURS["🟧"],
    "y": COLOURS["🟨"],
    "g": COLOURS["🟩"],
    "b": COLOURS["🟦"],
    "p": COLOURS["🟪"],
    "w": COLOURS["⬜"],
    "c": "#35b8d6",  # cyan
    "k": "#ec5fa4",  # pink
    "n": "#7a4a26",  # brown
    "m": "#ead9b0",  # cream
    "d": "#3d4046",  # dark grey
}

# Each board has "text" and, optionally, "art" and "tiles".
#   text:  one string per row of cells, left-aligned, starting from the top
#          row inside the margin. Fewer rows than fit leaves the rest blank.
#   art:   pixel art, right-aligned as a block and starting from the top row
#          inside the margin. Every panel is split into 2 x 2 pixels, so art
#          is drawn at twice the resolution of the text: two strings per row
#          of cells and two letters per cell.
#   tiles: whole panels of colour, one letter per panel. This is a map of the
#          entire board from its top-left corner, so it can run into the
#          margin and off the edges.
# In art and tiles each letter is a PAINT colour and "." is empty. Neither may
# overlap or touch the text.
#
# A board can be a terminal instead: give it "session" in place of "text", a
# list of (command, lines of output) pairs. Each command is typed out behind a
# cursor, its output appears, and the cursor is left blinking on a new prompt.
# A session starts one row lower than text does, clear of a title bar in "tiles".
BOARDS = [
    {
        "session": [
            ("WHOAMI", ["LUCEAN"]),
        ],
        "tiles": ["drygdddddddddddddddddd"],  # a window's title bar and buttons
    },
    {
        "text": ["RUST / PYTHON / JVM", "", "DATA SCIENCE", "AI ENGINEERING"],
        "art": [  # a bar chart, kept clear of the long first row of text
            "..........",
            "..........",
            "..........",
            "........oo",
            "......yyoo",
            "..bb..yyoo",
            "..bbggyyoo",
            "ppbbggyyoo",
        ],
    },
    {
        "text": ["SNUG.RS", "", "A COSY WORK", "ENVIRONMENT"],
        "art": [  # a house with a chimney, a lit window and a door
            "....rr.n..",
            "...rrrrn..",
            "..rrrrrr..",
            ".rrrrrrrr.",
            "..mmmmmm..",
            "..myymnm..",
            "..myymnm..",
            "..mmmmnm..",
        ],
    },
    {
        "text": ["SPACESHIP-JJ", "", "JJ-VCS &", "ZSH PROMPT"],
        "art": [  # a rocket
            ".....rr...",
            "....rrrr..",
            "....wccw..",
            "....wwww..",
            "...rwwwwr.",
            "..rrwwwwrr",
            "....oyyo..",
            ".....oo...",
        ],
    },
    {
        "text": ["VESTABOARD.RS", "", "COMING SOON"],
        "art": [  # diagonal rainbow stripes
            "roygcbpkro",
            "oygcbpkroy",
            "ygcbpkroyg",
            "gcbpkroygc",
            "cbpkroygcb",
            "bpkroygcbp",
            "pkroygcbpk",
            "kroygcbpkr",
        ],
    },
]

# The colour flap, if any, that shows a given colour.
FLAP_FOR = {colour: flap for flap, colour in COLOURS.items()}

# The order of the flaps on each wheel. A cell flips forward through this
# order until it reaches the character it needs.
FLAPS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890!@#$()-+&=;:'\"%,./?" + "".join(COLOURS)

# Timing, in seconds.
PERIOD = 6.0  # one message, including the flip to the next
HOLD = 4.5  # how long a message stays still
STEP = 0.06  # one flap
MAX_STEPS = 10  # cap on flaps per change, to keep the file small
COL_LAG = 0.025  # each column starts slightly after the one to its left
ROW_LAG = 0.05
HALF_LAG = 0.035  # the bottom half of a flap lands after the top half

# A terminal session. Times are in seconds.
PROMPT = "$ "
CURSOR = "🟩"
TYPE_STEP = 0.14  # one keystroke
THINK = 0.6  # a fresh prompt, before typing starts
ENTER = 0.4  # a typed command before it runs, and its output before the next prompt
BLINK = 0.6  # the cursor on, and then off

# Geometry, in SVG user units.
CW, CH = 30, 42  # cell
GAP = 4
PAD = 16
PX, PY = CW + GAP, CH + GAP
WIDTH = PAD * 2 + COLS * PX - GAP
HEIGHT = PAD * 2 + ROWS * PY - GAP

OUT = Path(__file__).resolve().parent.parent / "assets" / "splitflap.svg"

# A face is what one cell shows: a character from FLAPS, or, for pixel art,
# a tuple of four PAINT letters (top left, top right, bottom left, bottom right).


def tile_face(key):
    """A whole panel of one PAINT colour: the wheel's own colour flap if it has one."""
    return FLAP_FOR.get(PAINT[key], (key,) * 4)


def layout(board):
    """Place a board's text, art and tiles; return a ROWS x COLS grid of faces."""
    text, art, tiles = board["text"], board.get("art", []), board.get("tiles", [])
    max_rows, max_cols = ROWS - 2 * MARGIN, COLS - 2 * MARGIN
    if len(text) > max_rows:
        raise ValueError(f"more than {max_rows} rows of text: {text}")
    grid = [[" "] * COLS for _ in range(ROWS)]
    for r, row in enumerate(text):
        if len(row) > max_cols:
            raise ValueError(f"row is longer than {max_cols} cells: {row!r}")
        unknown = set(row) - set(FLAPS)
        if unknown:
            raise ValueError(f"no flap for {sorted(unknown)} in {row!r}")
        grid[MARGIN + r][MARGIN : MARGIN + len(row)] = row
    lettering = [row[:] for row in grid]

    def place(row, col, face, what):
        near = (i for i in (col - 1, col, col + 1) if 0 <= i < COLS)
        if any(lettering[row][i] != " " for i in near):
            raise ValueError(
                f"{what} overlap or touch the text in row {row + 1} of the board"
            )
        grid[row][col] = face

    for rows, what in ((art, "art"), (tiles, "tiles")):
        unknown = set("".join(rows)) - set(PAINT) - {"."}
        if unknown:
            raise ValueError(f"no paint for {sorted(unknown)} in {what}: {rows}")

    if len(tiles) > ROWS or any(len(row) > COLS for row in tiles):
        raise ValueError(f"tiles are larger than the {COLS} x {ROWS} board: {tiles}")
    for r, row in enumerate(tiles):
        for c, key in enumerate(row):
            if key != ".":
                place(r, c, tile_face(key), "tiles")

    if art:
        # Pad the art to a whole number of cells: extra pixels go on the left
        # (it is right-aligned) and on the bottom (it starts from the top).
        drawn = max(len(row) for row in art)
        width = drawn + drawn % 2
        pixels = [row.ljust(drawn, ".").rjust(width, ".") for row in art]
        pixels += ["." * width] * (len(pixels) % 2)
        if len(pixels) > 2 * max_rows or width > 2 * max_cols:
            raise ValueError(
                f"art is larger than {2 * max_cols} x {2 * max_rows} pixels: {art}"
            )
        left = COLS - MARGIN - width // 2
        for r in range(len(pixels) // 2):
            for c in range(width // 2):
                face = tuple(
                    pixels[2 * r + dy][2 * c + dx] for dy in (0, 1) for dx in (0, 1)
                )
                if face != (".",) * 4:
                    place(MARGIN + r, left + c, face, "art")
    return grid


def session_text(board):
    """The lines a finished terminal session leaves on the board."""
    lines = []
    for command, output in board["session"]:
        lines += [PROMPT + command, *output]
    return lines + [PROMPT + CURSOR]


def session_steps(board):
    """A terminal session being typed, as (lines, seconds) steps up to its last output."""
    steps, done = [], []
    for command, output in board["session"]:
        steps.append((done + [PROMPT + CURSOR], THINK))
        steps += [
            (done + [PROMPT + command[:n] + CURSOR], TYPE_STEP) for n in range(1, len(command))
        ]
        steps.append((done + [PROMPT + command + CURSOR], ENTER))
        done = done + [PROMPT + command, *output]
        steps.append((done, ENTER))
    return steps


def board_text(board):
    """The text a board ends up showing."""
    return session_text(board) if "session" in board else board["text"]


def timeline():
    """One loop of the animation, as a list of (grid, seconds, quick) frames.

    A board is a frame that shows for PERIOD and then flaps to the next. A
    terminal is first typed out in short frames, and blinks its cursor while
    it shows; quick marks a frame that changes to the next in a single flip.
    """
    frames, lead = [], 0
    for i, board in enumerate(BOARDS):
        if "session" in board:
            def show(lines):
                return layout({**board, "text": ["", *lines]})

            on = show(session_text(board))
            off = show(session_text(board)[:-1] + [PROMPT.strip()])
            typing = [(show(lines), seconds, True) for lines, seconds in session_steps(board)]
            blinks = int(HOLD / (2 * BLINK))
            showing = [(on, BLINK, True), (off, BLINK, True)] * blinks
            showing.append((on, PERIOD - 2 * BLINK * blinks, False))
        else:
            typing, showing = [], [(layout(board), PERIOD, False)]
        if i == 0:
            lead = len(typing)
        frames += typing + showing
    # Start the loop on the first board as it ends up, so that is what a still
    # image shows; its typing then plays at the end of the loop.
    return frames[lead:] + frames[:lead]


def wheel_index(face):
    """Where a face sits on the wheel. Pixel-art faces get an arbitrary but fixed place."""
    if isinstance(face, str):
        return FLAPS.index(face)
    return sum(map(ord, face)) % len(FLAPS)


def flap_path(a, b):
    """The faces a cell shows on its way from a to b, ending with b."""
    end = wheel_index(b)
    steps = min((end - wheel_index(a)) % len(FLAPS), MAX_STEPS) or 1
    return [FLAPS[(end - i) % len(FLAPS)] for i in range(steps - 1, 0, -1)] + [b]


def glyph(face, y):
    """One flap face, drawn in cell coordinates with its top edge at y."""
    if face == " ":
        return ""
    if isinstance(face, str):
        if face in COLOURS:
            return f'<rect y="{y}" width="{CW}" height="{CH}" fill="{COLOURS[face]}"/>'
        return f'<text x="{CW / 2:g}" y="{y + 31}">{escape(face)}</text>'

    # Pixel art: draw as few rectangles as the four pixels allow, so that
    # neighbouring pixels of one colour have no seam between them.
    top, bottom = face[:2], face[2:]
    bands = (
        [(top, y, CH)]
        if top == bottom
        else [(top, y, CH / 2), (bottom, y + CH / 2, CH / 2)]
    )
    out = []
    for (left, right), by, h in bands:
        runs = (
            [(left, 0, CW)]
            if left == right
            else [(left, 0, CW / 2), (right, CW / 2, CW / 2)]
        )
        for key, x, w in runs:
            if key != ".":
                at = f'x="{x:g}" ' if x else ""
                out.append(
                    f'<rect {at}y="{by:g}" width="{w:g}" height="{h:g}" fill="{PAINT[key]}"/>'
                )
    return "".join(out)


def build():
    frames = timeline()
    starts = [sum(seconds for _, seconds, _ in frames[:k]) for k in range(len(frames))]
    total = sum(seconds for _, seconds, _ in frames)
    slack = PERIOD - HOLD
    longest = (COLS - 1) * COL_LAG + (ROWS - 1) * ROW_LAG + MAX_STEPS * STEP + HALF_LAG
    if longest > slack:
        raise ValueError(
            f"flips take up to {longest:.2f}s but only {slack:.2f}s is free"
        )

    defs, rules, cells = [], [], []
    for r in range(ROWS):
        for c in range(COLS):
            x, y = PAD + c * PX, PAD + r * PY
            # The strip is every face this cell shows over one loop, stacked
            # vertically. The animation steps the strip up one face at a time.
            strip, times = [frames[0][0][r][c]], []
            for k, (grid, seconds, quick) in enumerate(frames):
                a, b = grid[r][c], frames[(k + 1) % len(frames)][0][r][c]
                if a == b:
                    continue
                if quick:
                    # One flip as the frame ends. At the end of the loop the
                    # animation restarting on its first face is that flip.
                    if k < len(frames) - 1:
                        strip.append(b)
                        times.append(starts[k] + seconds)
                    continue
                # The flaps to the next frame fill the end of this one.
                start = starts[k] + seconds - (PERIOD - HOLD) + c * COL_LAG + r * ROW_LAG
                for j, ch in enumerate(flap_path(a, b), 1):
                    strip.append(ch)
                    times.append(start + j * STEP)

            if not times:
                face = glyph(strip[0], 0)
                if face:
                    cells.append(
                        f'<svg x="{x}" y="{y}" width="{CW}" height="{CH}">{face}</svg>'
                    )
                continue

            n = r * COLS + c
            faces = "".join(glyph(ch, i * CH) for i, ch in enumerate(strip))
            defs.append(f'<g id="s{n}">{faces}</g>')
            keyframes = "0%{transform:translateY(0)}" + "".join(
                f"{t / total * 100:.3f}%{{transform:translateY(-{i * CH}px)}}"
                for i, t in enumerate(times, 1)
            )
            rules.append(f"@keyframes k{n}{{{keyframes}}}.k{n}{{animation-name:k{n}}}")
            half = CH / 2
            cells.append(
                f'<svg x="{x}" y="{y}" width="{CW}" height="{half:g}">'
                f'<g class="f k{n}"><use href="#s{n}"/></g></svg>'
                f'<svg x="{x}" y="{y + half:g}" width="{CW}" height="{half:g}" '
                f'viewBox="0 {half:g} {CW} {half:g}">'
                f'<g class="f b k{n}"><use href="#s{n}"/></g></svg>'
            )

    def spoken(board):
        rows = ("".join(ch for ch in row if ch not in COLOURS).strip() for row in board_text(board))
        return " ".join(row for row in rows if row)

    label = "Split-flap display cycling through: " + "; ".join(spoken(b) for b in BOARDS)
    inner_w, inner_h = COLS * PX - GAP, ROWS * PY - GAP
    style = (
        'text{font:700 27px ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace;'
        "fill:#f4f4f0;text-anchor:middle}"
        f".f{{animation:{total:g}s step-end infinite}}"
        f".b{{animation-delay:{HALF_LAG}s}}"
        + "".join(rules)
        + "@media (prefers-reduced-motion:reduce){.f{animation:none!important}}"
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{escape(label)}">'
        f"<title>{escape(label)}</title>"
        f"<style>{style}</style>"
        "<defs>"
        f'<pattern id="cell" x="{PAD}" y="{PAD}" width="{PX}" height="{PY}" patternUnits="userSpaceOnUse">'
        f'<rect width="{CW}" height="{CH}" rx="2" fill="#1c1c1f"/></pattern>'
        f'<pattern id="hinge" x="{PAD}" y="{PAD}" width="{PX}" height="{PY}" patternUnits="userSpaceOnUse">'
        f'<rect width="{CW}" height="{CH / 2:g}" fill="#fff" opacity=".05"/>'
        f'<rect y="{CH / 2 - 0.5:g}" width="{CW}" height="1" fill="#000" opacity=".85"/></pattern>'
        + "".join(defs)
        + "</defs>"
        f'<rect x=".5" y=".5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="10" fill="#0b0b0c" stroke="#3a3a3f"/>'
        f'<rect x="{PAD}" y="{PAD}" width="{inner_w}" height="{inner_h}" fill="url(#cell)"/>'
        + "".join(cells)
        + f'<rect x="{PAD}" y="{PAD}" width="{inner_w}" height="{inner_h}" fill="url(#hinge)"/>'
        "</svg>\n"
    )


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build(), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
