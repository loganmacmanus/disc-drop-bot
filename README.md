## ⚠️ WARNING: FOR TESTING AND EDUCATIONAL PURPOSES ONLY

**Using this bot breaks Roblox's Terms of Use. Your Roblox account can be permanently banned.** This repository is shared to show the computer-vision and automation techniques. It is not an invitation to use it on a live account. You use it entirely at your own risk; the author accepts no responsibility for bans, lost progress or anything else.

---

<p align="center"><img src="assets/icon.png" width="96" alt="Disc Drop Bot icon"></p>

<h1 align="center">Disc Drop Bot</h1>

<p align="center">A Windows app that plays <b>Disc Drop</b> in the Atlanthian Arcade of the Roblox game <b>Loomian Legacy</b>.<br>Pick a goal score, press Start, and it plays for you.</p>

---

## What it does

Disc Drop is the arcade's match-3 game. You swap two neighbouring discs to line up 3 or more of a kind. Longer lines and chain combos score more. The game ends at 999,999 points, when you press Quit, or when no swap can clear anything. You get 1 Tix per 500 points.

| Goal | Why pick it | Time per game |
|---|---|---|
| **100K** | A quick game, about 200 Tix | ~4 min |
| **250K** | About 500 Tix | ~10 min |
| **500K** | Unlocks the **Ace Disc Saddle** in the Arcade Shop (about 1,000 Tix) | ~20 min |
| **MAX** | 999,999 unlocks the **Expert Disc Saddle** (about 2,000 Tix) | ~40 min |

Times are based on a real 100K game: 103,400 points in 79 moves and 4.1 minutes, with "Play like a human" on.

When the score reaches your goal, the bot clicks **Quit** so the score and Tix count. With **MAX** it plays until the game ends on its own at 999,999. It can also play several games in a row and press **F** at the machine to start the next one. Each game costs 250 Loomicoins.

## Download and install

1. Open this repo's **[Releases](../../releases)** page and download **`DiscDropBot.exe`**. You don't need Python.
2. Windows may show *"Windows protected your PC"* because the app isn't code-signed. Click **More info → Run anyway**.
3. Optional: right-click the exe → **Send to → Desktop (create shortcut)** for a desktop icon.

**Requirements:** Windows 10 or 11, with Roblox running **in a window** (not fullscreen).

## How to use

1. Open Roblox and walk to a Disc Drop machine in the Atlanthian Arcade (Entertainment District).
2. Open **Disc Drop Bot**, pick a goal and how many games to play, then press **Start** (or **F8**).
3. Press **F** at the machine to start a game. The bot takes over as soon as the discs appear.
4. Keep the Roblox window in front and don't move the mouse; the bot drags discs with it. Press **F8** at any time to stop instantly.

Your settings and game history (best score, which saddles are unlocked) are saved in `%APPDATA%\DiscDropBot\`.

## How it works

- **Sees the screen.** It screenshots the Roblox window, finds the gray game panel and reads each of the 64 discs by its colours. It reads the score with the game's own digit shapes. It never reads or changes Roblox's memory.
- **Waits for the board to settle.** It moves only when every disc has landed, nothing is about to clear, and the board has been still for a moment.
- **Picks a swap.** It tries every legal swap on a copy of the board, including the chain reactions that follow. New discs that drop in are unknown, so it plays each swap several times with random new discs. It picks the swap that scores well **and** leaves plenty of moves open, because a board with no moves ends the game.
- **Drags the disc.** Just like a player: press on one disc, slide onto its neighbour, release.
- **Plays like a human** (optional, on by default):
  - it pauses to "think" before each move, sometimes longer;
  - the mouse moves in curves and doesn't hit the exact centre of a disc;
  - now and then it picks a nearly-as-good move instead of the best one;
  - it takes short breaks during long games.

Game facts the bot is built on, measured from a real recording:
- 8×8 board with 7 colours, plus two wildcards. An **Ace** disc matched with 2 like discs clears its whole row or column. A **Barblast** disc matched with 2 like discs clears the 8 discs around it.
- A swap that doesn't make a line is swapped back after about a quarter of a second.
- A line of 3 scores 100 and a line of 4 scores 300; chain combos score more.

In 24 simulated 500-move games, the bot ran out of moves about once every 3,000 moves.

## Build from source

Needs Python 3.15 on Windows.

```powershell
git clone https://github.com/loganmacmanus/disc-drop-bot.git
cd disc-drop-bot
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

`build.ps1` installs the pinned packages from `requirements.txt`, builds `dist\DiscDropBot.exe`, and puts a **Disc Drop Bot** shortcut on your desktop. To run without building, use `python main.py`.

Run the tests with `python -m unittest discover -s tests -t .` To also check the vision against a recording, set `DISCDROP_VIDEO` to its path first (needs `opencv-python`).

### Project layout

| Path | What's inside |
|---|---|
| `disc_bot/vision.py` | Finds the board and reads the discs, the score and the Quit button |
| `disc_bot/rules.py` | The game's rules: matches, wildcards, chain reactions, falling discs |
| `disc_bot/brain.py` | Chooses the swap |
| `disc_bot/human.py` | Human-like timing and mouse drags |
| `disc_bot/bot.py` | Main loop: capture → read → wait to settle → choose → drag |
| `disc_bot/gui.py` | The desktop window |
| `disc_bot/winapi.py` | Windows input and window helpers |
| `disc_bot/sim.py` | Offline game simulator used for testing |
| `tools/calibrate.py` | Learns disc colours and digit shapes from a recording |
| `tools/replay_video.py` | Runs the vision over a recording and checks it |
| `tests/` | Rule and brain tests, vision tests on recorded frames, and a dry run of the full bot loop |

## Disclaimer

This is a fan-made tool and isn't affiliated with Loomian Legacy or Roblox. Automating gameplay can break Roblox's rules. Use it at your own risk.
