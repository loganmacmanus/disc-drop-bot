"""Reads the Disc Drop board from a screenshot (numpy BGR/BGRA array).

Measured on the owner's 1920x1080 recording (all sizes scale with the panel width):
  background          (25, 25, 25) dark gray with faint grid lines
  board panel         gray 31..61 (a diagonal gradient), 958 px wide
  grid                8x8, inset 8/958 of the panel width from its left and right edges,
                      cells 117.75 px; header (timer + "Score: 000000") above the grid
Disc types: 7 colours plus two wildcards (Ace, Barblast). An empty tile shows while discs
fall. Every disc type is told apart by a small colour histogram (see FEATURES).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

N = 8
PANEL_REF_W = 958.0
GRID_MARGIN = 8.0 / PANEL_REF_W     # grid inset from the panel's left/right edge
# Disc sprites sit a little high in their tiles, so the colour mass is centred above the
# tile centre. Measured: centre-of-colour is 0.128 cells above the true tile centre.
SPRITE_LIFT = 0.128

# --- disc codes -------------------------------------------------------------------------
WAVE, VORTEX, COMPASS, STAR, CRESCENT, FIRE, WEB = range(7)
ACE, BARBLAST, EMPTY = 7, 8, 9
UNKNOWN = -1
COLORS = 7
NAMES = ["Wave", "Vortex", "Compass", "Star", "Crescent", "Fire", "Web",
         "Ace", "Barblast", "Empty"]
SHORT = "WVCSRFGAB."   # one letter per code, for logs and tests
WILD = (ACE, BARBLAST)

# Centroids of the cell features below, one row per disc code 0..9. Calibrated from the
# owner's recording (tools/calibrate.py). Columns: 12 hue bins of 30 degrees (saturated
# pixels), then white, light-gray and near-black pixel fractions.
CENTROIDS = np.array([
    [0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.036, 0.357, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000],  # Wave
    [0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.015, 0.265, 0.000, 0.000, 0.000, 0.000, 0.291],  # Vortex
    [0.041, 0.000, 0.000, 0.000, 0.000, 0.000, 0.301, 0.051, 0.000, 0.000, 0.000, 0.000, 0.010, 0.102, 0.000],  # Compass
    [0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.260, 0.000, 0.000, 0.000, 0.000, 0.000, 0.153, 0.015, 0.000],  # Star
    [0.117, 0.378, 0.005, 0.000, 0.000, 0.000, 0.066, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.010, 0.000],  # Crescent
    [0.250, 0.117, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.051, 0.005, 0.000, 0.000],  # Fire
    [0.000, 0.000, 0.000, 0.352, 0.153, 0.010, 0.005, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.020],  # Web
    [0.010, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.102, 0.138, 0.020, 0.082, 0.000, 0.000, 0.015],  # Ace
    [0.000, 0.036, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.031, 0.209, 0.031],  # Barblast
    [0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000, 0.000],  # Empty
], dtype=np.float32)
MAX_DIST = 0.30    # L1 distance above which a cell is UNKNOWN

# Sampling grid inside each cell (fractions of a cell)
_S = np.linspace(0.14, 0.86, 14)


@dataclass
class Board:
    x: float      # grid left (px, in the image)
    y: float      # grid top
    cell: float   # cell pitch (px)

    @property
    def size(self) -> float:
        return self.cell * N

    def center(self, r: int, c: int) -> tuple[int, int]:
        return int(self.x + (c + 0.5) * self.cell), int(self.y + (r + 0.5) * self.cell)

    def scaled(self, dx: float, dy: float) -> "Board":
        return Board(self.x + dx, self.y + dy, self.cell)


# ----------------------------------------------------------------------------- features
def _hsv_feats(px: np.ndarray) -> np.ndarray:
    """px: (..., P, 3) BGR uint8 -> (..., 15) features."""
    p = px.astype(np.float32)
    b, g, r = p[..., 0], p[..., 1], p[..., 2]
    mx = p.max(-1)
    mn = p.min(-1)
    d = mx - mn
    v = mx / 255.0
    s = np.where(mx > 0, d / np.maximum(mx, 1), 0)
    dd = np.maximum(d, 1e-6)
    h = np.where(mx == r, (g - b) / dd % 6,
                 np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60.0  # 0..360
    colored = (s > 0.35) & (v > 0.3)
    bins = (h // 30).astype(np.int32) % 12
    P = px.shape[-2]
    hist = np.zeros(px.shape[:-2] + (12,), np.float32)
    for k in range(12):
        hist[..., k] = ((bins == k) & colored).sum(-1) / P
    white = ((s < 0.25) & (v > 0.75)).mean(-1)
    gray = ((s < 0.25) & (v > 0.3) & (v <= 0.75)).mean(-1)
    dark = (v < 0.085).mean(-1)   # true black only; the panel itself is never below ~25/255
    return np.concatenate([hist, white[..., None], gray[..., None], dark[..., None]], -1)


def sample_cells(img: np.ndarray, b: Board) -> np.ndarray:
    """(8, 8, P, 3) BGR samples from the middle of every cell."""
    ys = (b.y + (np.arange(N)[:, None] + _S[None, :]) * b.cell).astype(int).ravel()
    xs = (b.x + (np.arange(N)[:, None] + _S[None, :]) * b.cell).astype(int).ravel()
    ys = np.clip(ys, 0, img.shape[0] - 1)
    xs = np.clip(xs, 0, img.shape[1] - 1)
    k = len(_S)
    s = img[ys][:, xs, :3]
    return s.reshape(N, k, N, k, 3).transpose(0, 2, 1, 3, 4).reshape(N, N, k * k, 3)


def cell_features(img: np.ndarray, b: Board) -> np.ndarray:
    return _hsv_feats(sample_cells(img, b))


def classify(feats: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """feats (..., 15) -> (codes, distance). Codes are UNKNOWN when nothing is close."""
    d = np.abs(feats[..., None, :] - CENTROIDS).sum(-1)
    codes = d.argmin(-1)
    dist = d.min(-1)
    codes = np.where(dist <= MAX_DIST, codes, UNKNOWN)
    return codes.astype(np.int8), dist


def read_grid(img: np.ndarray, b: Board) -> tuple[np.ndarray, np.ndarray]:
    return classify(cell_features(img, b))


# ----------------------------------------------------------------------------- board
def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    start = None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        elif not v and start is not None:
            runs.append((start, i - 1))
            start = None
    if start is not None:
        runs.append((start, len(mask) - 1))
    return runs


def _panel_columns(img: np.ndarray) -> tuple[int, int] | None:
    """Left/right edge of the gray board panel. The background is a flat (25,25,25);
    the panel never is in its upper half (its gradient darkens toward the bottom right)."""
    h = img.shape[0]
    g = img[int(h * 0.08):int(h * 0.45):2, :, :3].astype(np.int16)
    mx, mn = g.max(-1), g.min(-1)
    bg = (mx <= 29) & (mn >= 20) & (mx - mn <= 5)
    runs = _runs(bg.mean(0) < 0.3)
    if not runs:
        return None
    left, right = max(runs, key=lambda r: r[1] - r[0])
    if right - left < 0.2 * img.shape[1] and right - left < 160:
        return None
    return left, right


def _grid_top(img: np.ndarray, x0: float, cell: float) -> float | None:
    """Vertical grid offset from the phase of the disc-colour row profile (period = cell)."""
    reg = img[:, int(x0):int(x0 + N * cell), :3].astype(np.int16)
    sat = (reg.max(-1) - reg.min(-1)) > 60
    p = sat.mean(1)
    if p.sum() < 1:
        return None
    y = np.arange(len(p))
    z = (p * np.exp(-2j * np.pi * y / cell)).sum()
    phi = (np.angle(z) / (2 * np.pi) * cell) % cell
    best = None
    for n in range(-1, int(len(p) / cell) + 2):
        top = phi - cell / 2 + n * cell + SPRITE_LIFT * cell
        if top < -2 or top + N * cell > len(p) + 2:
            continue
        s = p[max(0, int(top)):int(top + N * cell)].sum()
        if best is None or s > best[0]:
            best = (s, top)
    return None if best is None else max(0.0, best[1])


def find_board(img: np.ndarray, min_known: int = 48) -> Board | None:
    """Locate the 8x8 grid. Returns None unless most cells read as known discs/tiles."""
    cols = _panel_columns(img)
    if cols is None:
        return None
    left, right = cols
    w = right - left + 1
    margin = w * GRID_MARGIN
    cell = (w - 2 * margin) / N
    if cell < 18 or N * cell > img.shape[0]:
        return None
    x0 = left + margin
    top = _grid_top(img, x0, cell)
    if top is None:
        return None
    b = Board(x0, top, cell)
    codes, _ = read_grid(img, b)
    # count real discs only: an empty tile looks like any flat area, so a wrong offset
    # on an empty board could otherwise pass
    if int(((codes >= 0) & (codes != EMPTY)).sum()) < min_known:
        return None
    return b


def board_signature(img: np.ndarray, b: Board) -> np.ndarray:
    """Coarse copy of the grid used to tell when everything has stopped moving."""
    step = max(2, int(b.size / 160))
    y0, x0 = int(b.y), int(b.x)
    y1, x1 = int(b.y + b.size), int(b.x + b.size)
    return img[y0:y1:step, x0:x1:step, :3].astype(np.int16)


def changed_pixels(a: np.ndarray, b: np.ndarray) -> float:
    if a.shape != b.shape:
        return 1.0
    return float((np.abs(a - b).max(-1) > 40).mean())


# ----------------------------------------------------------------------------- score
# 10x14 bitmaps of the header's pixel-font digits, as rows of '#'/'.'.
DIGITS: dict[str, list[str]] = {
    "0": ["...####...", "...####...", ".##..###..", ".#...###..", "##.....###", "##.....###", "##.....###", "##.....###", "##.....###", "###....###", ".###...#..", ".###...#..", "...####...", "...####..."],
    "1": ["...####...", "...####...", "..#####...", "..#####...", "...####...", "...####...", "...####...", "...####...", "...####...", "...####...", "...####...", "...####...", "##########", "##########"],
    "2": [".########.", ".########.", "###....###", "###....###", "......####", "......####", "...######.", "...######.", ".######...", ".######...", "####......", "####......", "##########", "##########"],
    "3": ["..########", "..########", "......###.", "......###.", "....###...", "....###...", "...######.", "...######.", ".......###", ".......###", "###....###", "###....###", "..#######.", "..#######."],
    "4": ["....####..", "....####..", "...#####..", "...#####..", ".###..##..", ".###..##..", "###...##..", "###...##..", "##########", "##########", "......##..", "......##..", "......##..", "......##.."],
    "5": ["#########.", "########..", "###.......", "###.......", "#########.", "#########.", ".......###", ".......###", ".......###", ".......###", "###....###", "###....###", "..#######.", "..#######."],
    "6": ["...######.", "...#####..", ".###......", ".###......", "###.......", "###.......", "#########.", "#########.", "###....###", "###....###", "###....###", "###....###", ".########.", ".########."],
    "7": ["##########", "##########", "###....###", "###....###", "......###.", "......##..", "....###...", "....###...", "...###....", "...###....", "...###....", "...###....", "...###....", "...###...."],
    "8": ["..#####...", "..#####...", "###....##.", "###....##.", "####...##.", "####...##.", "..#####...", "..#####...", "##...#####", "##...#####", "##.....###", "#......###", "..#######.", "..#######."],
    "9": [".########.", ".########.", "###....###", "###....###", "###....###", "###....###", ".#########", ".#########", ".......###", ".......###", "......###.", "......###.", "..#####...", ".######..."],
}
_DIGIT_ARR: list[tuple[str, np.ndarray]] = []


def _digit_templates() -> list[tuple[str, np.ndarray]]:
    if not _DIGIT_ARR:
        for ch, rows in DIGITS.items():
            _DIGIT_ARR.append((ch, np.array([[c == "#" for c in r] for r in rows], np.float32)))
    return _DIGIT_ARR


def _resize_nearest(m: np.ndarray, h: int, w: int) -> np.ndarray:
    ys = (np.arange(h) + 0.5) * m.shape[0] / h
    xs = (np.arange(w) + 0.5) * m.shape[1] / w
    return m[ys.astype(int)][:, xs.astype(int)]


def _area_resize(m: np.ndarray, h: int, w: int) -> np.ndarray:
    """Box-filter resize of a 0/1 mask (like cv2.INTER_AREA) by supersampling."""
    big = _resize_nearest(m.astype(np.float32), h * 8, w * 8)
    return big.reshape(h, 8, w, 8).mean((1, 3))


def header_region(b: Board) -> tuple[int, int, int, int]:
    """(x0, y0, x1, y1) of the right half of the header bar above the grid."""
    hdr_h = b.cell * 0.55
    return (int(b.x + b.size * 0.5), int(max(0, b.y - hdr_h)),
            int(b.x + b.size), int(b.y - b.cell * 0.04))


def read_score(img: np.ndarray, b: Board) -> int | None:
    """OCR the 6-digit score from the header. None if it can't be read cleanly."""
    x0, y0, x1, y1 = header_region(b)
    if y1 - y0 < 6:
        return None
    reg = img[y0:y1, x0:x1, :3].astype(np.int16)
    m = reg.mean(-1) > 170
    # keep only the text band: rows that hold the tallest run of white
    rows = np.nonzero(m.any(1))[0]
    if len(rows) == 0:
        return None
    runs = _runs(m.any(0))
    glyphs = [(a, c) for a, c in runs if (c - a + 1) >= b.cell * 0.05]
    if len(glyphs) < 6:
        return None
    tmpl = _digit_templates()
    if not tmpl:
        return None
    out = ""
    for a, c in glyphs[-6:]:
        g = m[:, a:c + 1]
        ys = np.nonzero(g.any(1))[0]
        g = g[ys.min():ys.max() + 1]
        if g.shape[0] < b.cell * 0.17:
            return None
        v = _area_resize(g, 14, 10)
        best = min(tmpl, key=lambda t: float(np.abs(v - t[1]).mean()))
        if float(np.abs(v - best[1]).mean()) > 0.22:
            return None
        out += best[0]
    return int(out)


# ----------------------------------------------------------------------------- quit button
QUIT_RED = np.array([54, 47, 153])   # BGR of the round red Quit button right of the grid


def find_quit(img: np.ndarray, b: Board) -> tuple[int, int] | None:
    """Centre of the red Quit button (to the right of the grid), or None."""
    x0 = int(b.x + b.size + b.cell * 0.1)
    x1 = min(img.shape[1], int(b.x + b.size + b.cell * 2.0))
    y0, y1 = max(0, int(b.y)), min(img.shape[0], int(b.y + b.size))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    reg = img[y0:y1:2, x0:x1:2, :3].astype(np.int16)
    m = np.abs(reg - QUIT_RED).max(-1) <= 30
    need = max(12, int((b.cell * 0.25) ** 2 / 4 * 0.5))   # about half the button
    if m.sum() < need:
        return None
    ys, xs = np.nonzero(m)
    return int(x0 + np.median(xs) * 2), int(y0 + np.median(ys) * 2)
