"""Disc Drop rules, as far as the recording and the wiki show them.

* 8x8 board, 7 colours. Swap two neighbouring discs; the swap only counts if it lines up
  3+ of a kind (otherwise the game swaps them back).
* Ace and Barblast discs are wildcards: one of them plus 2 like discs in a line is a match.
  A matched Ace clears its whole row (horizontal match) or column (vertical), or both.
  A matched Barblast clears the 8 discs around it.
* Cleared discs disappear, the ones above fall, and new random discs drop in from the top.
  New lines formed by the fall clear too (chain combos).
* The game ends at 999,999 points, on Quit, or when no swap can make a match.

Boards are flat lists of 64 ints, index r*8+c (row 0 is the top).
Values: 0..6 colours, ACE, BARBLAST, HOLE (cleared, waiting to fall), and BLOCK for
anything the bot can't read (or a refill it can't predict): never part of a match.
"""
from __future__ import annotations

import random

from .vision import ACE, BARBLAST, COLORS, EMPTY

N = 8
HOLE = EMPTY
BLOCK = -1
WILD = frozenset((ACE, BARBLAST))

# Lines of cell indices: 8 rows then 8 columns
ROWS = [[r * N + c for c in range(N)] for r in range(N)]
COLS = [[r * N + c for r in range(N)] for c in range(N)]
ROW_OF = [i // N for i in range(N * N)]
COL_OF = [i % N for i in range(N * N)]

# All 112 neighbouring pairs (a, b) with a < b
SWAPS: list[tuple[int, int]] = []
for _r in range(N):
    for _c in range(N):
        _i = _r * N + _c
        if _c + 1 < N:
            SWAPS.append((_i, _i + 1))
        if _r + 1 < N:
            SWAPS.append((_i, _i + N))


def _is_disc(v: int) -> bool:
    return 0 <= v < COLORS or v in WILD


def _line_marks(board: list[int], line: list[int], out: set[int],
                lengths: list[int] | None = None) -> None:
    """Add to `out` every cell of `line` that is part of a match. If `lengths` is given,
    append the length of every maximal matching segment."""
    n = len(line)
    i = 0
    last_end = -1
    while i <= n - 3:
        color = -1
        nonwild = 0
        j = i
        while j < n:
            v = board[line[j]]
            if v in WILD:
                pass
            elif 0 <= v < COLORS:
                if color < 0:
                    color = v
                elif v != color:
                    break
                nonwild += 1
            else:
                break
            j += 1
        if j - i >= 3 and nonwild >= 2:
            out.update(line[i:j])
            if lengths is not None and j != last_end:
                lengths.append(j - i)
            last_end = j
        i += 1


def find_matches(board: list[int], lengths: list[int] | None = None
                 ) -> tuple[set[int], set[int], set[int]]:
    """(all matched cells, cells matched in a row, cells matched in a column)."""
    h: set[int] = set()
    v: set[int] = set()
    for line in ROWS:
        _line_marks(board, line, h, lengths)
    for line in COLS:
        _line_marks(board, line, v, lengths)
    return h | v, h, v


def _local_match(board: list[int], i: int) -> bool:
    """Is cell i part of a match? Only looks at its own row and column."""
    out: set[int] = set()
    _line_marks(board, ROWS[ROW_OF[i]], out)
    if i in out:
        return True
    _line_marks(board, COLS[COL_OF[i]], out)
    return i in out


def swap_makes_match(board: list[int], a: int, b: int) -> bool:
    va, vb = board[a], board[b]
    if va == vb or not _is_disc(va) or not _is_disc(vb):
        return False
    board[a], board[b] = vb, va
    try:
        return _local_match(board, a) or _local_match(board, b)
    finally:
        board[a], board[b] = va, vb


def valid_moves(board: list[int]) -> list[tuple[int, int]]:
    return [(a, b) for a, b in SWAPS if swap_makes_match(board, a, b)]


def has_move(board: list[int]) -> bool:
    for a, b in SWAPS:
        if swap_makes_match(board, a, b):
            return True
    return False


class Refill:
    """Supplies new discs for the top of a column."""

    def __init__(self, rng: random.Random | None, p_ace: float = 0.002,
                 p_barblast: float = 0.003):
        self.rng = rng
        self.p_ace = p_ace
        self.p_bar = p_barblast

    def __call__(self) -> int:
        if self.rng is None:
            return BLOCK       # unknown: never matches
        x = self.rng.random()
        if x < self.p_ace:
            return ACE
        if x < self.p_ace + self.p_bar:
            return BARBLAST
        return self.rng.randrange(COLORS)


def clear_step(board: list[int]) -> tuple[int, int, list[int]]:
    """Clear every current match (with Ace/Barblast effects) in place.
    Returns (discs cleared, specials fired, line lengths). Does not apply gravity."""
    lengths: list[int] = []
    cells, h, v = find_matches(board, lengths)
    if not cells:
        return 0, 0, lengths
    fired = 0
    todo = [i for i in cells if board[i] in WILD]
    gone = set(cells)
    seen: set[int] = set()
    while todo:
        i = todo.pop()
        if i in seen:
            continue
        seen.add(i)
        fired += 1
        extra: list[int] = []
        if board[i] == ACE:
            if i in h or i not in v:
                extra += ROWS[ROW_OF[i]]
            if i in v:
                extra += COLS[COL_OF[i]]
        else:  # Barblast
            r, c = ROW_OF[i], COL_OF[i]
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < N and 0 <= cc < N:
                        extra.append(rr * N + cc)
        for j in extra:
            if j not in gone and board[j] != HOLE:
                gone.add(j)
                if board[j] in WILD:     # assume a special caught in a blast goes off too
                    todo.append(j)
    for i in gone:
        board[i] = HOLE
    return len(gone), fired, lengths


def gravity(board: list[int], refill: Refill) -> None:
    for c in range(N):
        col = [board[r * N + c] for r in range(N)]
        kept = [x for x in col if x != HOLE]
        new = [refill() for _ in range(N - len(kept))]
        for r, x in enumerate(new + kept):
            board[r * N + c] = x


def points(lengths: list[int], cleared: int, fired: int, chain: int) -> float:
    """Rough points for one clear step. Measured on the recording: a 3-line gives 100 and
    a 4-line 300 (so likely 600 for a 5-line); +800 pop-ups show when a special goes off,
    and chain combos give more. The exact formula isn't known; this only ranks moves."""
    base = sum(100.0 * (n - 2) * (n - 1) / 2 for n in lengths)
    in_lines = sum(lengths)
    base += 60.0 * max(0, cleared - in_lines) + 700.0 * fired
    return base * chain


def play(board: list[int], a: int, b: int, refill: Refill, max_chain: int = 30
         ) -> tuple[list[int], float, int, int]:
    """Make the swap and resolve all cascades. Returns (board, points, cleared, chains)."""
    bd = list(board)
    bd[a], bd[b] = bd[b], bd[a]
    total = 0.0
    cleared_all = 0
    chain = 0
    while chain < max_chain:
        cleared, fired, lengths = clear_step(bd)
        if not cleared:
            break
        chain += 1
        total += points(lengths, cleared, fired, chain)
        cleared_all += cleared
        gravity(bd, refill)
    return bd, total, cleared_all, chain
