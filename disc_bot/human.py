"""Human-like timing and mouse movement for Disc Drop.

The owner swaps discs by dragging one onto its neighbour (seen in the recording: a plain
click only highlights a disc). The bot does the same: press on disc A, slide to disc B,
release. With "Play like a human" on, the mouse travels in a curve with easing, the bot
"thinks" before each move, and it takes short breaks now and then.
"""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass

from . import winapi


@dataclass
class HumanProfile:
    enabled: bool = True
    think: tuple[float, float] = (0.35, 1.1)       # seconds to "look" before a move
    long_think_chance: float = 0.06                # sometimes stare at the board longer
    long_think: tuple[float, float] = (1.5, 3.5)
    wander: float = 0.12        # chance to pick a nearly-as-good (equally safe) move
    aim_jitter: float = 0.12    # press/release this far (in cells) from the disc centre
    break_every: tuple[int, int] = (140, 320)      # moves between short breaks
    break_secs: tuple[float, float] = (6.0, 20.0)
    between_games: tuple[float, float] = (3.0, 8.0)


class Humanizer:
    def __init__(self, profile: HumanProfile, rng: random.Random | None = None):
        self.p = profile
        self.rng = rng or random.Random()
        self._moves_until_break = self.rng.randint(*profile.break_every)

    # ------------------------------------------------------------------ timing
    def think_time(self) -> float:
        if not self.p.enabled:
            return 0.05
        if self.rng.random() < self.p.long_think_chance:
            return self.rng.uniform(*self.p.long_think)
        lo, hi = self.p.think
        return self.rng.triangular(lo, hi, lo + (hi - lo) * 0.3)

    def maybe_break(self) -> float:
        """Seconds of break to take now (0 = none)."""
        if not self.p.enabled:
            return 0.0
        self._moves_until_break -= 1
        if self._moves_until_break <= 0:
            self._moves_until_break = self.rng.randint(*self.p.break_every)
            return self.rng.uniform(*self.p.break_secs)
        return 0.0

    def pause_between_games(self) -> float:
        return self.rng.uniform(*self.p.between_games) if self.p.enabled else 1.5

    def jitter(self, cell: float) -> tuple[float, float]:
        if not self.p.enabled:
            return 0.0, 0.0
        j = self.p.aim_jitter * cell
        return self.rng.gauss(0, j / 2), self.rng.gauss(0, j / 2)

    # ------------------------------------------------------------------ mouse
    def _glide(self, tx: float, ty: float, speed: tuple[float, float], max_dur: float,
               should_stop) -> bool:
        """Move the cursor to (tx, ty) along a gentle curve. False if interrupted."""
        sx, sy = winapi.cursor_pos()
        dist = math.hypot(tx - sx, ty - sy)
        if not self.p.enabled or dist < 2:
            winapi.mouse_move(tx, ty)
            return True
        dur = min(max_dur, 0.08 + dist / self.rng.uniform(*speed))
        mx, my = (sx + tx) / 2, (sy + ty) / 2
        nx, ny = -(ty - sy), (tx - sx)
        norm = math.hypot(nx, ny) or 1
        bend = self.rng.uniform(-0.15, 0.15) * dist
        cx, cy = mx + nx / norm * bend, my + ny / norm * bend
        steps = max(8, int(dur * 120))
        t0 = time.perf_counter()
        for i in range(1, steps + 1):
            if should_stop():
                return False
            u = i / steps
            e = u * u * (3 - 2 * u)     # ease in-out
            px = (1 - e) ** 2 * sx + 2 * (1 - e) * e * cx + e * e * tx
            py = (1 - e) ** 2 * sy + 2 * (1 - e) * e * cy + e * e * ty
            winapi.mouse_move(px, py)
            winapi.precise_sleep_until(t0 + dur * u)
        winapi.mouse_move(tx, ty)
        return True

    def drag(self, ax: float, ay: float, bx: float, by: float, cell: float,
             should_stop=lambda: False) -> bool:
        """Press on (ax, ay), slide to (bx, by), release. False if interrupted."""
        jx, jy = self.jitter(cell)
        if not self._glide(ax + jx, ay + jy, (1600, 2600), 0.55, should_stop):
            return False
        time.sleep(self.rng.uniform(0.04, 0.10) if self.p.enabled else 0.03)
        winapi.mouse_button(True)
        try:
            time.sleep(self.rng.uniform(0.05, 0.11) if self.p.enabled else 0.04)
            kx, ky = self.jitter(cell)
            # slide in a few steps so the game sees the pointer travel while held
            sx, sy = winapi.cursor_pos()
            tx, ty = bx + kx * 0.5, by + ky * 0.5
            steps = self.rng.randint(7, 12) if self.p.enabled else 6
            dur = self.rng.uniform(0.09, 0.18) if self.p.enabled else 0.07
            t0 = time.perf_counter()
            for i in range(1, steps + 1):
                u = i / steps
                e = u * u * (3 - 2 * u)
                winapi.mouse_move(sx + (tx - sx) * e, sy + (ty - sy) * e)
                winapi.precise_sleep_until(t0 + dur * u)
            time.sleep(self.rng.uniform(0.03, 0.08) if self.p.enabled else 0.03)
        finally:
            winapi.mouse_button(False)
        return True

    def click(self, x: float, y: float, should_stop=lambda: False) -> bool:
        tx = x + (self.rng.gauss(0, 3) if self.p.enabled else 0)
        ty = y + (self.rng.gauss(0, 3) if self.p.enabled else 0)
        if not self._glide(tx, ty, (1300, 2200), 0.8, should_stop):
            return False
        time.sleep(self.rng.uniform(0.06, 0.16) if self.p.enabled else 0.03)
        winapi.mouse_button(True)
        time.sleep(self.rng.uniform(0.055, 0.12) if self.p.enabled else 0.05)
        winapi.mouse_button(False)
        return True

    def tap_key(self, key: str) -> None:
        winapi.key_event(key, up=False)
        time.sleep(self.rng.uniform(0.06, 0.13) if self.p.enabled else 0.05)
        winapi.key_event(key, up=True)
