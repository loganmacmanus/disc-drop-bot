"""Offline Disc Drop simulator for testing the brain (no Roblox needed)."""
from __future__ import annotations

import random

from . import brain, rules


def new_board(rng: random.Random) -> list[int]:
    """A random starting board with no ready-made matches and at least one legal move."""
    while True:
        bd = [rng.randrange(rules.COLORS) for _ in range(64)]
        for _ in range(200):
            cells, _, _ = rules.find_matches(bd)
            if not cells:
                break
            for i in cells:
                bd[i] = rng.randrange(rules.COLORS)
        if not rules.find_matches(bd)[0] and rules.has_move(bd):
            return bd


def play_game(seed: int, max_moves: int = 400, samples: int = 8, policy: str = "brain"
              ) -> dict:
    rng = random.Random(seed)
    world = random.Random(seed * 7919 + 1)     # the game's own randomness
    board = new_board(rng)
    score = 0.0
    moves = 0
    for moves in range(1, max_moves + 1):
        if policy == "brain":
            ch = brain.choose(board, rng, samples=samples)
            mv = None if ch is None else (ch.a, ch.b)
        else:  # first legal move, a weak baseline
            vm = rules.valid_moves(board)
            mv = vm[0] if vm else None
        if mv is None:
            return {"seed": seed, "moves": moves - 1, "score": score, "dead": True}
        board, pts, _, _ = rules.play(board, mv[0], mv[1], rules.Refill(world))
        score += pts
    return {"seed": seed, "moves": moves, "score": score,
            "dead": not rules.has_move(board)}
