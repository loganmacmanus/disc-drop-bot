"""Developer tool: run the bot's vision and settle logic over a gameplay recording.

For every settled board it reads the grid and the score, works out which swap the player
made (by replaying each legal swap with the rules and comparing with the next settled
board), and prints the score gained. Ends with a summary.

Usage: python -m tools.replay_video <video> [--scale=0.6] [--verbose] [--every=2]
Needs opencv-python (dev only; the app itself does not use it).
"""
from __future__ import annotations

import sys

import cv2
import numpy as np

from disc_bot import rules
from disc_bot.bot import SETTLE_SECS
from disc_bot.vision import EMPTY, SHORT, UNKNOWN, find_board, read_grid, read_score


def board_list(codes: np.ndarray) -> list[int]:
    return [int(x) if 0 <= x != EMPTY else rules.BLOCK for x in codes.ravel()]


def explain(before: list[int], after: list[int]) -> tuple | None:
    """Which legal swap turns `before` into something consistent with `after`?"""
    best = None
    for a, b in rules.valid_moves(before):
        bd, pts, cleared, chains = rules.play(before, a, b, rules.Refill(None))
        known = [i for i in range(64) if bd[i] >= 0]
        if not known:
            continue
        agree = sum(bd[i] == after[i] for i in known) / len(known)
        if best is None or agree > best[0]:
            best = (agree, a, b, cleared, chains)
    return best if best and best[0] > 0.97 else None


def main(path: str, scale: float = 1.0, verbose: bool = False, every: int = 2) -> None:
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 60
    i = -1
    board = None
    prev_codes = None
    stable_from = 0
    last_settled: tuple | None = None   # (frame, board list, score)
    settled_frames = 0
    moves = []
    unexplained = 0
    score_fail = 0
    not_found = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        i += 1
        if i % every:
            continue
        if scale != 1.0:
            frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if board is None or i % 120 == 0:
            nb = find_board(frame)
            if nb is None and board is not None:
                codes, _ = read_grid(frame, board)
                if int(((codes >= 0) & (codes != EMPTY)).sum()) < 40:
                    board = None
            elif nb is not None:
                if board is None:
                    print(f"board found at frame {i}: x={nb.x:.1f} y={nb.y:.1f} cell={nb.cell:.2f}")
                board = nb
            if board is None:
                not_found += 1
                continue
        codes, _ = read_grid(frame, board)
        if prev_codes is None or not np.array_equal(codes, prev_codes):
            prev_codes = codes
            stable_from = i
            continue
        if (i - stable_from) / fps < SETTLE_SECS or (codes == EMPTY).any():
            continue
        bl = board_list(codes)
        if rules.find_matches(bl)[0]:
            continue
        if last_settled and last_settled[1] == bl:
            continue
        sc = read_score(frame, board)
        settled_frames += 1
        if sc is None:
            score_fail += 1
        if last_settled is not None:
            ex = explain(last_settled[1], bl)
            delta = None if (sc is None or last_settled[2] is None) else sc - last_settled[2]
            if ex is None:
                unexplained += 1
            else:
                moves.append((i, ex[3], ex[4], delta))
            if verbose or ex is None:
                tag = "?" if ex is None else f"swap {divmod(ex[1], 8)}<->{divmod(ex[2], 8)} cleared>={ex[3]} chains>={ex[4]}"
                print(f"f{i:5d} score={sc} delta={delta} {tag}  unknown={(codes == UNKNOWN).sum()}")
        last_settled = (i, bl, sc)
    print(f"\nsettled boards: {settled_frames}, score unread: {score_fail}, "
          f"moves explained: {len(moves)}, unexplained: {unexplained}, "
          f"frames without board: {not_found}")
    if last_settled:
        print("last score read:", last_settled[2])
        print("\n".join("".join(SHORT[x] if x >= 0 else "?" for x in last_settled[1][r * 8:r * 8 + 8])
                        for r in range(8)))
    d = [(c, ch, de) for _, c, ch, de in moves if de is not None]
    if d:
        print("\nscore gained by first-step clear size (from swaps the rules explain):")
        for c in sorted(set(x[0] for x in d)):
            ds = [x[2] for x in d if x[0] == c]
            print(f"  cleared>={c:2d}: n={len(ds):3d} median={np.median(ds):6.0f} "
                  f"min={min(ds):6d} max={max(ds):6d}")


if __name__ == "__main__":
    sc = next((float(a.split("=")[1]) for a in sys.argv if a.startswith("--scale=")), 1.0)
    ev = next((int(a.split("=")[1]) for a in sys.argv if a.startswith("--every=")), 2)
    main(sys.argv[1], sc, "--verbose" in sys.argv, ev)
