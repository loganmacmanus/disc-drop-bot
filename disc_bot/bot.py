"""The bot loop: capture -> read the board -> wait until it settles -> pick a swap -> drag."""
from __future__ import annotations

import queue
import random
import threading
import time
from dataclasses import dataclass, field

import mss
import numpy as np

from . import brain, rules, winapi
from .human import Humanizer, HumanProfile
from .vision import (ACE, EMPTY, UNKNOWN, Board, find_board, find_quit, read_grid,
                     read_score)

SETTLE_SECS = 0.20      # the read board must stay identical this long before we move
POPUP_WAIT = 0.7        # wait this long for floating "+100" pop-ups to clear a cell
MATCH_WAIT = 1.5        # a stable board that still shows a match: act anyway after this
MOVE_TIMEOUT = 1.2      # after a drag, the board must start changing within this time
REVERT_WAIT = 1.5       # a rejected swap sits swapped for ~0.2-0.4 s, then swaps back
LOST_SECS = 2.0         # board gone this long (with Roblox focused) = game over
TIX_PER = 500           # 1 Tix per 500 score


@dataclass
class BotSettings:
    target_score: int = 500_000
    games: int = 1
    auto_replay: bool = False   # press F at the machine for the next game (250 each)
    humanize: bool = True


@dataclass
class Snapshot:
    """What the GUI shows. Sent from the bot thread through a queue."""
    status: str = "Idle"
    detail: str = ""
    running: bool = False
    score: int = 0
    target: int = 500_000
    games_done: int = 0
    games_total: int = 1
    moves: int = 0
    rate: float = 0.0          # points per minute this game
    grid: list = field(default_factory=list)
    last_move: tuple | None = None
    log: str | None = None
    result: dict | None = None


@dataclass
class Game:
    score: int = 0
    moves: int = 0
    rejected: int = 0
    started: float = 0.0
    finishing: bool = False    # clicked Quit at the target


class Bot(threading.Thread):
    def __init__(self, settings: BotSettings, out: queue.Queue):
        super().__init__(daemon=True, name="disc-drop-bot")
        self.s = settings
        self.out = out
        self._stop = threading.Event()
        self.rng = random.Random()
        self.human = Humanizer(HumanProfile(enabled=settings.humanize), self.rng)
        self.games_done = 0
        self.game: Game | None = None
        self.snap = Snapshot(running=True, target=settings.target_score,
                             games_total=settings.games)

    # ------------------------------------------------------------------ plumbing
    def stop(self) -> None:
        self._stop.set()

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()

    def _emit(self, **kw) -> None:
        for k, v in kw.items():
            setattr(self.snap, k, v)
        s = Snapshot(**{**self.snap.__dict__})
        self.snap.log = None
        self.snap.result = None
        try:
            self.out.put_nowait(s)
        except queue.Full:
            pass

    def log(self, msg: str) -> None:
        self._emit(log=time.strftime("%H:%M:%S  ") + msg)

    def _sleep(self, secs: float) -> bool:
        """Interruptible sleep. Returns False if the bot was stopped."""
        return not self._stop.wait(secs)

    # ------------------------------------------------------------------ main
    def run(self) -> None:
        try:
            with mss.mss() as sct:
                self.sct = sct
                self._main()
        except Exception as e:  # noqa: BLE001 - surface any crash in the GUI
            self.log(f"Error: {e!r}")
        finally:
            winapi.release_all_keys()
            self._emit(running=False, status="Stopped", detail="")

    def _grab(self, left: int, top: int, w: int, h: int) -> np.ndarray:
        return np.asarray(self.sct.grab({"left": left, "top": top, "width": w, "height": h}))

    def _window(self):
        hwnd = winapi.find_roblox()
        if not hwnd:
            self._emit(status="Waiting for Roblox", detail="Open Roblox (windowed).")
            return None, None
        if winapi.is_minimized(hwnd):
            self._emit(status="Roblox is minimized", detail="Restore the Roblox window.")
            return hwnd, None
        return hwnd, winapi.client_rect(hwnd)

    def _main(self) -> None:
        self.log(f"Started - target {self.s.target_score:,}, {self.s.games} game(s).")
        replay_tries = 0
        last_f = 0.0
        while not self.stopping and self.games_done < self.s.games:
            hwnd, rect = self._window()
            if not rect:
                self._sleep(0.5)
                continue
            board = find_board(self._grab(*rect))
            if board is None:
                waiting_next = self.games_done > 0 and self.game is None
                if (waiting_next and self.s.auto_replay and winapi.is_foreground(hwnd)
                        and replay_tries < 3 and time.time() - last_f > 4.0):
                    if replay_tries == 0:
                        wait = self.human.pause_between_games()
                        self._emit(status="Next game soon", detail=f"Pressing F in {wait:.0f}s...")
                        if not self._sleep(wait):
                            break
                    replay_tries += 1
                    last_f = time.time()
                    self.log("Pressing F to start the next game (250 Loomicoins).")
                    self.human.tap_key("f")
                    continue
                if waiting_next and self.s.auto_replay and replay_tries >= 3:
                    detail = "Couldn't restart by pressing F. Stand at a Disc Drop machine and press F."
                else:
                    detail = "Walk to a Disc Drop machine and press F to play."
                self._emit(status="Waiting for a game", detail=detail)
                self._sleep(0.3)
                continue
            replay_tries = 0
            reason = self._play(hwnd, rect, board)
            if reason == "moved":
                continue               # window moved or resized: find the board again
            if reason == "over":
                self._finish_game()
        if not self.stopping:
            self.log("All games finished.")
            self._emit(status="Done", detail=f"Played {self.games_done} game(s).")

    def _finish_game(self) -> None:
        g = self.game
        self.game = None
        if g is None:
            return
        self.games_done += 1
        ok = g.score >= self.s.target_score
        mins = (time.time() - g.started) / 60
        self.log(f"Game {self.games_done} over: score {g.score:,} in {g.moves} moves, "
                 f"{mins:.1f} min (~{g.score // TIX_PER} Tix)"
                 f"{' - target reached!' if ok else ''}")
        self._emit(games_done=self.games_done, score=g.score, moves=g.moves,
                   result={"score": g.score, "target": self.s.target_score, "ok": ok,
                           "moves": g.moves, "minutes": round(mins, 1), "time": time.time()})

    # ------------------------------------------------------------------ one game
    def _play(self, hwnd: int, rect, b_full: Board) -> str:
        """Play on this board until the game ends ("over"), the window moves ("moved")
        or the bot stops ("stopped")."""
        c = b_full.cell
        # capture the grid, the score header above it and the Quit button to its right
        ox = int(max(0, b_full.x - 0.2 * c))
        oy = int(max(0, b_full.y - 0.65 * c))
        w = int(min(rect[2], b_full.x + b_full.size + 2.2 * c) - ox)
        h = int(min(rect[3], b_full.y + b_full.size + 0.1 * c) - oy)
        left, top = rect[0] + ox, rect[1] + oy
        b = Board(b_full.x - ox, b_full.y - oy, c)

        if self.game is None:
            self.game = Game(started=time.time())
            self.log(f"Game {self.games_done + 1}: board found "
                     f"({c:.0f} px discs). Playing to {self.s.target_score:,}.")
        g = self.game
        self._emit(status="Playing", detail="", moves=g.moves, score=g.score)

        stable_since = 0.0
        prev_codes: np.ndarray | None = None
        lost_since = 0.0
        paused = False
        banned: set[tuple[int, int]] = set()
        banned_for: bytes | None = None
        fails = 0
        swapped_view: np.ndarray | None = None   # the board as it looks mid-swap
        last_rect_check = time.perf_counter()
        last_emit = 0.0

        while not self.stopping:
            now = time.perf_counter()
            if now - last_rect_check > 1.0:
                last_rect_check = now
                r2 = winapi.client_rect(hwnd) if winapi.find_roblox() == hwnd else None
                if r2 != tuple(rect):
                    return "moved" if r2 else "over"
            focused = winapi.is_foreground(hwnd)
            if not focused:
                if not paused:
                    paused = True
                    winapi.release_all_keys()
                    self._emit(status="Paused - Roblox not focused",
                               detail="Click the Roblox window to continue.")
                time.sleep(0.1)
                continue
            if paused:
                paused = False
                stable_since = 0.0
                prev_codes = None
                self._emit(status="Playing", detail="")

            img = self._grab(left, top, w, h)
            codes, _ = read_grid(img, b)
            if int((codes >= 0).sum()) < 40:
                # mostly unreadable: board covered or gone (game over, menu, chat...).
                # Clear animations make cells unreadable too, but only for a moment.
                lost_since = lost_since or now
                if now - lost_since > LOST_SECS:
                    return "over"
                time.sleep(0.03)
                continue
            lost_since = 0.0

            if prev_codes is None or not np.array_equal(codes, prev_codes):
                prev_codes = codes
                stable_since = now
                time.sleep(0.01)
                continue
            quiet = now - stable_since
            if quiet < SETTLE_SECS or (codes == EMPTY).any():
                time.sleep(0.01)
                continue
            if swapped_view is not None and np.array_equal(codes, swapped_view):
                if quiet < REVERT_WAIT:
                    # our two discs traded places but nothing cleared: the game is about
                    # to swap them back (the move didn't count)
                    time.sleep(0.02)
                    continue
                swapped_view = None   # it stayed: accept the board as it is
            if (codes == UNKNOWN).any() and quiet < POPUP_WAIT:
                time.sleep(0.02)
                continue
            board = [int(x) if 0 <= x != EMPTY else rules.BLOCK for x in codes.ravel()]
            if rules.find_matches(board)[0] and quiet < MATCH_WAIT:
                time.sleep(0.02)       # the game is about to clear these
                continue

            # ---- settled: read the score and decide
            sc = read_score(img, b)
            if sc is not None and g.score <= sc <= g.score + 250_000:
                g.score = sc
            if now - last_emit > 0.25:
                last_emit = now
                mins = max(1e-6, (time.time() - g.started) / 60)
                self._emit(score=g.score, moves=g.moves, grid=board, rate=g.score / mins)
            if g.score >= self.s.target_score and not g.finishing:
                if self.s.target_score >= 999_999:
                    pass  # the game ends by itself at 999,999
                else:
                    return self._quit(hwnd, rect, img, b, ox, oy)

            key = bytes(codes.astype(np.int8).tobytes())
            if key != banned_for:
                banned, banned_for = set(), key
            choice = brain.choose(board, self.rng, samples=10,
                                  wander=self.human.p.wander if self.s.humanize else 0.0,
                                  banned=banned)
            if choice is None:
                self._emit(status="No moves left", detail="The game should end now.")
                time.sleep(0.2)
                continue

            pause = self.human.maybe_break()
            if pause:
                self.log(f"Taking a short break ({pause:.0f}s).")
                self._emit(status="Short break", detail=f"Back in {pause:.0f}s.")
                if not self._sleep(pause):
                    return "stopped"
                self._emit(status="Playing", detail="")
                prev_codes = None
                continue
            if not self._sleep(self.human.think_time()):
                return "stopped"
            if not winapi.is_foreground(hwnd):
                continue
            # the board must not have changed while we were thinking
            img2 = self._grab(left, top, w, h)
            if not np.array_equal(read_grid(img2, b)[0], codes):
                prev_codes = None
                continue

            ax, ay = b.center(*divmod(choice.a, 8))
            bx, by = b.center(*divmod(choice.b, 8))
            self._emit(last_move=(choice.a, choice.b))
            ok = self.human.drag(left + ax, top + ay, left + bx, top + by, c,
                                 should_stop=lambda: self.stopping)
            if not ok:
                return "stopped"
            # wait for the swap to start
            t0 = time.perf_counter()
            changed = False
            while time.perf_counter() - t0 < MOVE_TIMEOUT and not self.stopping:
                time.sleep(0.015)
                cur = read_grid(self._grab(left, top, w, h), b)[0]
                if not np.array_equal(cur, codes):
                    changed = True
                    break
            swapped_view = codes.copy().ravel()
            swapped_view[choice.a], swapped_view[choice.b] = codes.ravel()[choice.b], codes.ravel()[choice.a]
            swapped_view = swapped_view.reshape(codes.shape)
            if changed:
                # it may still swap back if the game disagrees; the next settle tells us
                g.moves += 1
                fails = 0
                prev_codes = None
                banned.add((choice.a, choice.b))   # only matters if the board comes back
            else:
                fails += 1
                banned.add((choice.a, choice.b))
                g.rejected += 1
                if fails in (3, 10):
                    self.log("Swaps aren't registering. Is the Roblox window in front and "
                             "not covered?")
        return "stopped"

    def _quit(self, hwnd, rect, img, b: Board, ox: int, oy: int) -> str:
        g = self.game
        g.finishing = True
        self.log(f"Reached {g.score:,}! Clicking Quit to collect the Tix.")
        self._emit(status="Target reached", detail="Clicking Quit.")
        pos = find_quit(img, b)
        if pos is None:
            self.log("Couldn't find the Quit button - press it yourself.")
            self._emit(status="Target reached", detail="Press Quit in Roblox to collect.")
        else:
            if not self._sleep(self.human.think_time()):
                return "stopped"
            self.human.click(rect[0] + ox + pos[0], rect[1] + oy + pos[1],
                             should_stop=lambda: self.stopping)
        # wait for the board to go away
        for _ in range(100):
            if not self._sleep(0.1):
                return "stopped"
            if find_board(self._grab(*rect)) is None:
                return "over"
        return "over"
