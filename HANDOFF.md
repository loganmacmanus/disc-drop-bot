# Handoff: Loomian Legacy arcade bots

This file is for whoever builds the next arcade bot, whether a person or a fresh Claude session. It covers what the Zuelooong bot does, which parts can be reused, what we learned the hard way, and a starting plan for the other three arcade games.

Repo: https://github.com/loganmacmanus/zuelooong-bot (private) · Release: v1.0.0 (`ZuelongBot.exe`)

---

## 1. Status of the Zuelooong bot

| Item | State |
|---|---|
| Planner (Hamiltonian cycle + safe shortcuts) | 1000/1000 simulated games reach Level 250 |
| Vision + tracker | Verified on the owner's 57 s recording (results matched the on-screen LV 3 and LV 11), also at 60% window size |
| Full bot loop | Dry-run against the recording in real time: no errors, game over detected, Play Again button found |
| Desktop app + exe + desktop shortcut | Built and launches |
| **Live test inside Roblox** | **Not done yet.** Still unknown: whether Roblox accepts the SendInput scan codes, the top snake speed at Level 50+, and Tix payout per level |

If the live test fails, check in this order:
1. **The keys don't register.** Confirm Roblox is the foreground window. Then try sending the key-down earlier or holding it longer (`human.py` → `hold_ms`).
2. **The bot reports "Turn not taken" often.** The press is landing after the tick. Lower `reaction` in `HumanProfile` or raise the safety margin in `Humanizer.press_offset`.
3. **The board isn't found.** The UI colors may differ from the recording. Re-sample them (section 4) and update the constants at the top of `vision.py`.

---

## 2. Arcade facts (from the Loomian Legacy wiki, Atlanthian Arcade page)

The Atlanthian Arcade is in Atlanthian City, Entertainment District. The games are on the bottom floor and the Tix shop is on the top floor. Each game costs **Loomicoins (₺)** to play and pays out **Tix**.

| Game | Cost | Tix payout | Style | Saddle unlock |
|---|---|---|---|---|
| **Zuelooong** (done) | ₺100 | Scales with level | Snake, 16×16, max Level 250 | Zuelong Saddle L: Level 100+ |
| **Disc Drop** | ₺250 | 1 per 500 score | Match-3 (swap discs, lines of 3+) | Ace Disc Saddle: 500,000 · Expert Disc Saddle: 999,999 (max) |
| **Dodgy Dobo** | ₺100 | 1 per point | Flappy Bird | Dobo Saddle D: score 100+ |
| **Propae Pummel** | ₺250 | 1 per 1,000 score | Whack-a-mole, 1 min 15 s | Propae Saddle K: 50,000+ |

Each saddle costs 1000 Tix in the shop once it's unlocked. You can also buy Tix directly at 100 R$ for 3000.

**Disc Drop details.** The game ends at 999,999 points, when you quit, or when no move can clear any discs.
- *Ace Disc* matched with 2 like discs clears its whole row or column, or both if it matches both ways.
- *Barblast Disc* matched clears the 8 discs around it.
- The bigger the match and the more chain combos, the more points.
- A separate glitched machine behind the Arcade Key door has Elephage discs. Matching 3 of them starts an Elephage battle, and these discs show up once per 10,000 points.

**Dodgy Dobo details.** You get 1 point per obstacle passed, and you die on touching the ground or an obstacle. The background changes every 20 points (icy cave → red cave → ocean → lush cave → volcano) and cycles back to the start after 100. **Vision must not rely on background colors.**

**Propae Pummel details.** You hit Propaes before they sink back down.
- Points by Propae type: +100, +250, +500, +750, and +200/+300/+400/+500/+1,000 for gold. One type is −200, so **never hit that one**.
- After 4 gold hits, a King Propae spawns in the center. Hitting it makes the hammer much bigger for a short time. If it's missed, every gold hit after that spawns another King.

---

## 3. Reusable code (copy these into the next project)

| File | Reuse as-is? | What it gives you |
|---|---|---|
| `zuelong_bot/winapi.py` | **Yes** | Finds the Roblox window (title `"Roblox"`), gets the client rect, checks foreground, sends **scan-code** keys (`SCAN` map: add keys as needed), absolute mouse moves/clicks, global F8 polling, DPI awareness, 1 ms timer, `precise_sleep_until` |
| `zuelong_bot/human.py` | **Yes** (tune it) | Log-normal reaction delay clamped to a deadline, key-hold times, curved bezier mouse with overshoot, break schedule |
| `zuelong_bot/config.py` | **Yes** (rename folder) | Settings + history JSON in `%APPDATA%\<App>` |
| `zuelong_bot/gui.py` | Template | Dark tkinter UI: `PillButton`, cards, goal selector, live canvas, stats, log, F8 toggle, queue-based updates from the bot thread |
| `zuelong_bot/bot.py` | Pattern | Bot thread with an outer state machine (wait for window → wait for board → play → game over → Play Again) and a tight inner capture loop with a scheduled key-event queue |
| `zuelong_bot/vision.py` | Partly | `find_board` (find a colored border via row/column projections, then refine), `find_play_again` (blue button search), `board_signature` + `changed_pixels` (detect frame changes) |
| `tools/replay_video.py`, `tests/dryrun_bot.py` | **Yes** (the method) | Test vision and the whole bot loop against a recording, with no Roblox needed |
| `build.ps1`, `tools/make_icon.py` | **Yes** | One-file windowed exe with icon + desktop shortcut |

**Suggested next step:** pull the shared parts (`winapi`, `human`, `config`, the GUI shell and the bot thread skeleton) into a shared package like `arcade_common/`. Then each game only needs its own `vision`, `brain` and `rules`. Maybe even one app with a game picker.

---

## 4. How we built it (repeat this for each game)

1. **Get a recording from the owner.** Use 1920×1080 at 60 fps, Roblox windowed, covering the start screen, gameplay and game over. The Zuelooong one was a 57 s `.mkv`. Ask about controls and input buffering too.
2. **Extract frames with OpenCV.** `cv2.VideoCapture`, one frame every N, saved at half size for viewing. Look at the start, mid-game and game over.
3. **Measure the board.** Make a mask of the border color, then use row/column projections for the outer and inner edges. Look at the intensity profile for grid lines; Zuelooong's cells are 935/16 ≈ 58.4 px.
4. **Sample exact colors (BGR)** for the border while playing and after game over, empty cells, sprites, and buttons. Put them as constants at the top of `vision.py`.
5. **Find the tick signal.** Count changed pixels between consecutive frames. Zuelooong jumps in exactly one frame per move and is otherwise frozen, which made detecting moves trivial and very reliable. Check whether the new game behaves the same way.
6. **Write a simulator** with the same rules, then prove the strategy offline over thousands of seeded runs before touching Roblox.
7. **Replay the recording through vision + tracker.** Compare against what's on screen (the level shown at game over). Repeat at a smaller scale (`--scale=0.6`) to cover smaller windows.
8. **Dry-run the real bot loop** against the recording with fake winapi functions (`tests/dryrun_bot.py`).
9. **Build the GUI, exe and shortcut,** then commit, release, and do a live test.

---

## 5. Gotchas we hit (don't relearn these)

**Vision and timing**
- **Corners aren't covered.** The snake body is drawn as a smooth curve, so a cell's center isn't covered at corners. Don't rely on per-cell occupancy for the body; model it from the rules and use vision for *when* things happen and *where the head went*.
- **The fruit hides the head.** When the head enters the fruit cell, the change looks small. The proof is the fruit vanishing that same frame, so use that.
- **Fruit moves in the eat frame.** When the head eats, the fruit relocates in the same frame. Process the move *before* updating the fruit position, or eats get missed.
- **Two ways a game starts.** Sometimes the board appears empty and the snake spawns about 0.5 s later. Sometimes the snake is already there. Either way there's about 0.77 s from board appearance to the first move. Start tracking only when exactly the start cell is occupied, and poll quickly while the board is empty.
- **The cursor shows in recordings.** It caused small frame-diff noise of about 0.1% of pixels. The move threshold is 0.4%. A live `mss` capture doesn't include the cursor.
- **Capture only the board** (plus a one-cell margin) during play for speed. Grab the full client area only while searching for the board.
- **Don't detect Play Again at a fixed point.** Search the area left of the board for the button color, which survives layout and scale changes.

**Input**
- **Use scan codes.** Roblox needs scan codes (`KEYEVENTF_SCANCODE`); virtual-key codes can be ignored. W=0x11, A=0x1E, S=0x1F, D=0x20.
- **Never leave a key stuck down.** When rescheduling a key press, send any pending key-ups first. Release all keys on stop, pause and exit.
- **Pause when Roblox isn't focused.** Only send input when Roblox is the foreground window; otherwise pause and say so in the UI.
- **Keep human jitter inside the deadline.** All humanization is clamped to `period − latency − margin`. Human-like must never mean missing an input.

**Python, build and environment**
- **Python 3.15 works** with numpy 2.5.5, mss 10.2.0, pillow 13.0.0, pyinstaller 6.22.3 and opencv-python 5.1.0.95 (dev only). tkinter (Tk 9.0) is built in, so no PySide6 is needed.
- **Create `mss` in the thread that uses it** (`with mss.mss()` inside `run()`).
- **A one-file PyInstaller exe runs as 2 processes.** Kill both when testing (`Get-Process ZuelongBot | Stop-Process`).
- **Windows PowerShell 5.1 adds a UTF-8 BOM** with `Out-File -Encoding utf8`. That put an invisible character at the start of the GitHub release notes. Write with `New-Object Text.UTF8Encoding $false`.
- **Git and the GitHub CLI** are installed by winget at `C:\Program Files\Git\cmd` and `C:\Program Files\GitHub CLI`. Add them to PATH in each new shell.
- **GitHub sign-in:** the interactive `gh auth login` prompt didn't accept keypresses in the Claude app's terminal panel. What worked was running `gh auth login --web` in the background, reading the one-time code from its output, and approving it at github.com/login/device in Chrome. gh is now signed in as `loganmacmanus`.
- **Privacy rules for the repo:**
  - Keep it private.
  - Commit with the GitHub no-reply email; this repo uses a local `git config` set to the `…@users.noreply.github.com` address.
  - Never commit recordings: `.gitignore` blocks `*.mkv`/`*.mp4`/images because they show usernames and chat.
  - Never commit `dist/` or `build/`.
  - Ship the exe as a Release asset with its SHA-256 in the notes.

---

## 6. Starting plans for the other games

### Dodgy Dobo (Flappy Bird): easiest next target
- **Goal options:** 100 (saddle), plus maybe 150 and 200. Each point is 1 Tix, so long runs pay well.
- **Vision:** find the Dobo's height and the next gap's top and bottom edges. Detect obstacles by shape or edges, not color, because the backgrounds change every 20 points.
- **Control:** a flap key or click (confirm which from the recording). Use a physics model: measure gravity and flap impulse from the recording by tracking the Dobo's y-position over frames, then flap when the predicted path drops below the gap's safe band.
- **Risk:** the game is continuous, not tick-based, so control-loop latency matters. Measure the capture → input delay; aim for under 20 ms.
- **Need from owner:** a recording with several passes, especially 0 → 25 to cover a background change, and the flap control.

### Propae Pummel (whack-a-mole)
- **Goal options:** 50,000 (saddle), or "max score".
- **Vision:** classify each Propae by color/sprite into its point value, and **always skip the −200 one**. Watch for the King Propae in the center.
- **Strategy:** greedy by value ÷ travel time for the hammer. Always hit gold Propaes to trigger the King, and grab the King quickly (the bigger hammer catches several at once).
- **Control:** mouse aim + click. Reuse `human.move_and_click`, but use a faster profile; the full-length curve is too slow here.
- **Need from owner:** a recording of a full 75 s round including a King spawn, and whether the hammer follows the mouse or uses keys.

### Disc Drop (match-3): hardest
- **Goal options:** 500,000 (Ace saddle) or 999,999 (Expert saddle). These are long games.
- **Vision:** grid of disc types (sample a color/sprite signature per type, including Ace and Barblast). Detect when the board settles before reading it.
- **Strategy:** search every possible swap, simulate the clears, gravity and cascades, and score each move. Prefer moves that clear Ace/Barblast discs and set up combos, and do a lookahead or Monte-Carlo over unknown refills. Avoid states with no moves left, because the game ends there.
- **Control:** mouse drag or two clicks per swap (confirm which).
- **Need from owner:** a recording, the grid size, how swaps work, and ideally a few clear board screenshots.

---

## 7. Owner preferences (carry these over)

- **Goal presets** as buttons, like 100 / 110 / 200 / 250 here.
- **"Play like a human"** on by default.
- **A real Windows app** with a desktop icon.
- **Python 3.15.**
- **Private GitHub repo** with nothing personal in it, plus a Release with the exe.
- **Plain-language descriptions** on GitHub.

---

## 8. Disc Drop bot (built 2026-11-26)

Repo: https://github.com/loganmacmanus/disc-drop-bot (private) · Release: v1.0.0 (`DiscDropBot.exe`). Same layout as Zuelooong (`disc_bot/` with `vision`, `rules`, `brain`, `bot`, `gui`, `human`, `winapi`, `config`).

| Item | State |
|---|---|
| Vision (board, 10 cell types, score OCR, Quit button) | Verified on the owner's 3.7 min recording at 100% and 60% size; every settled score read correctly; 15 unit/video tests pass |
| Brain | In 24 simulated 500-move games: about 1 dead board per 3,000 moves, ~280 points per move |
| Full bot loop | Dry run against the recording: board found, score read, swaps dragged, Quit clicked at target, game end detected (~112 Tix, matching the real payout) |
| **Live test inside Roblox** | **Not done yet.** Unknown: whether SendInput drags register in Roblox, and the real dead-board rate |

**What we learned (Disc Drop)**
- **Swaps are drags.** Press on a disc, slide onto a neighbour, release. A plain click only highlights a disc; pressing elsewhere clears the highlight.
- **Rejected swaps pause before swapping back** (~0.2-0.4 s, long enough to look settled). After its own drag the bot waits up to 1.5 s if the board shows exactly the swapped discs.
- **Ace and Barblast are wildcards** ("matched with 2 like discs"). The Ace spins in place but still classifies as Ace.
- **Board geometry**: the gray panel is found from columns that aren't the flat (25,25,25) background (upper half only: the panel's gradient is darkest bottom-right). Grid inset = 8/958 of panel width. Vertical offset = phase of the "colourful pixels" row profile, plus 0.128 cell because sprites sit high in their tiles.
- **Classification** = 12-bin hue histogram + white/gray/black fractions, nearest centroid (L1). "Black" must be v < 0.085: the panel's dark corner reached 0.13 and broke it once.
- **Empty board trap**: an empty tile looks like any flat area, so `find_board` only counts real discs.
- **Score**: 3-line = 100, 4-line = 300 (measured). Popups like +800 for specials. 1 Tix per 500, paid on Quit. Quit has no confirmation.
- **Survival beats points**: weighting "legal moves left afterwards" heavily (300 per move, capped at 20) cut dead boards 4x for a ~30% points cost, which more than doubles the odds of reaching 500K.
- **Fandom blocks automated fetches (HTTP 402)**; read the wiki in Chrome instead.
- **Seeking in an .mkv is slow** (decodes from a keyframe each time). Read sequentially for analysis.
