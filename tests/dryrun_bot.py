"""Runs the real Bot loop against a recording in real time, with a fake window and mouse.

The recorded game obviously ignores our drags, so most drags "don't register" here; the
point is to exercise the whole loop end to end: finding the board, waiting for it to
settle, reading the score, choosing swaps, dragging, and spotting the end of the game.
Run: python -m tests.dryrun_bot <video> [start_frame] [seconds]
"""
import queue
import sys
import time

import cv2
import numpy as np

from disc_bot import bot as botmod
from disc_bot import winapi


def main(path, start=12500, seconds=16.0, target=500_000):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    cap.set(cv2.CAP_PROP_POS_FRAMES, start)
    for _ in range(int(seconds * fps)):
        ok, f = cap.read()
        if not ok:
            break
        frames.append(np.dstack([f, np.full(f.shape[:2], 255, np.uint8)]))
    h, w = frames[0].shape[:2]
    drags, clicks, keys = [], [], []
    t0 = [None]

    def now():
        return round(time.perf_counter() - t0[0], 2)

    def grab(self, left, top, gw, gh):
        if t0[0] is None:
            t0[0] = time.perf_counter()
        i = min(len(frames) - 1, int((time.perf_counter() - t0[0]) * fps))
        return frames[i][top:top + gh, left:left + gw]

    botmod.Bot._grab = grab
    winapi.find_roblox = lambda: 1
    winapi.client_rect = lambda hwnd: (0, 0, w, h)
    winapi.is_minimized = lambda hwnd: False
    winapi.is_foreground = lambda hwnd: True
    winapi.release_all_keys = lambda: None
    botmod.Humanizer.drag = lambda self, ax, ay, bx, by, cell, should_stop=None: (
        drags.append((now(), int(ax), int(ay), int(bx), int(by))) or True)
    botmod.Humanizer.click = lambda self, x, y, should_stop=None: (
        clicks.append((now(), int(x), int(y))) or True)
    botmod.Humanizer.tap_key = lambda self, k: keys.append((now(), k))

    q = queue.Queue(maxsize=100000)
    b = botmod.Bot(botmod.BotSettings(target_score=target, games=1, auto_replay=False,
                                      humanize=True), q)
    b.start()
    b.join(timeout=seconds + 4)
    b.stop()
    b.join(timeout=3)
    last = None
    while not q.empty():
        s = q.get()
        if s.log:
            print("LOG", s.log)
        last = s
    print(f"final: status={last.status} score={last.score} moves={last.moves} "
          f"games_done={last.games_done}")
    print(f"drags: {len(drags)}  first few: {drags[:4]}")
    print(f"clicks: {clicks}  keys: {keys}")
    return last, drags, clicks


if __name__ == "__main__":
    a = sys.argv
    main(a[1], int(a[2]) if len(a) > 2 else 12500, float(a[3]) if len(a) > 3 else 16.0,
         int(a[4]) if len(a) > 4 else 500_000)
