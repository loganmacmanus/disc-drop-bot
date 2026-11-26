"""Picks the next swap.

Every legal swap is played out on a copy of the board, cascades included. Discs that will
drop in from the top are unknown, so each swap is also played several times with random
refills (the same random refills for every swap, so they're compared fairly). The score is
the average points, minus a big penalty when the board is left with no legal move (the
game would end), plus a lot of credit for keeping many moves available.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from . import rules

DEAD_PENALTY = 50_000.0
# Tuned in simulation (500-move games): weighting the moves left afterwards this heavily
# cut dead boards ~4x (to ~1 per 3,000 moves) for ~30% fewer points per move, which more
# than doubles the chance of reaching 500K.
MOBILITY = 300.0      # value per legal move left afterwards (up to MOB_CAP)
MOB_CAP = 20
POINTS_W = 0.5        # weight of the expected points
LOW_PENALTY = 2000.0  # extra penalty when only 1-2 moves are left


@dataclass
class Choice:
    a: int
    b: int
    value: float
    sure_points: float   # points from the swap with no new discs (a lower bound)
    dead_risk: float     # share of samples that ended with no legal move
    options: int         # legal swaps on the board before moving


def choose(board: list[int], rng: random.Random, samples: int = 10,
           wander: float = 0.0, banned: set[tuple[int, int]] | None = None
           ) -> Choice | None:
    moves = [m for m in rules.valid_moves(board) if not banned or m not in banned]
    if not moves:
        return None
    seeds = [rng.getrandbits(32) for _ in range(samples)]
    scored: list[Choice] = []
    for a, b in moves:
        _, sure, _, _ = rules.play(board, a, b, rules.Refill(None))
        total = 0.0
        dead = 0
        mob = 0
        low = 0
        for s in seeds:
            after, pts, _, _ = rules.play(board, a, b, rules.Refill(random.Random(s)))
            total += pts
            n_moves = len(rules.valid_moves(after))
            mob += min(n_moves, MOB_CAP)
            if n_moves <= 2:
                low += 1
            if n_moves == 0:
                dead += 1
        k = len(seeds)
        value = POINTS_W * total / k - DEAD_PENALTY * dead / k + MOBILITY * mob / k - LOW_PENALTY * low / k
        scored.append(Choice(a, b, value, sure, dead / k, len(moves)))
    scored.sort(key=lambda ch: ch.value, reverse=True)
    best = scored[0]
    if wander > 0 and len(scored) > 1 and rng.random() < wander:
        # a human doesn't always see the best move: take a nearly-as-good, equally safe one
        near = [ch for ch in scored[1:4]
                if ch.dead_risk <= best.dead_risk and ch.value >= 0.8 * best.value]
        if near:
            return rng.choice(near)
    return best
