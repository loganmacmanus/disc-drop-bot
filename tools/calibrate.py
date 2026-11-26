"""Learns disc colour signatures and score-digit bitmaps from a gameplay recording.

    python -m tools.calibrate <recording.mkv>

Seeds come from one hand-labelled frame of the owner's recording (frame 1800, score 008800),
one Ace (frame 9533) and one empty tile (frame 280). Every settled cell in the video is then
assigned to its nearest seed and the medians become the centroids. Prints Python to paste
into disc_bot/vision.py. Needs opencv-python (dev only).
"""
from __future__ import annotations

import sys

import cv2
import numpy as np

from disc_bot import vision as V

LAYOUT_1800 = [
    "CGVWSWWC",
    "SSCGCCVF",
    "VRRSFWGB",
    "FVWGFFRW",
    "SFVFCSFV",
    "WRFRFVFR",
    "SSCCSSRV",
    "GFVWFSRW",
]
LETTER = {"W": V.WAVE, "V": V.VORTEX, "C": V.COMPASS, "S": V.STAR, "R": V.CRESCENT,
          "F": V.FIRE, "G": V.WEB, "B": V.BARBLAST}


def geometry(img):
    left, right = V._panel_columns(img)
    w = right - left + 1
    m = w * V.GRID_MARGIN
    cell = (w - 2 * m) / V.N
    top = V._grid_top(img, left + m, cell)
    return V.Board(left + m, top, cell)


def main(path: str) -> None:
    cap = cv2.VideoCapture(path)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    def frame(i):
        cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = cap.read()
        return f if ok else None

    f = frame(1800)
    b = geometry(f)
    print(f"# geometry at frame 1800: x={b.x:.1f} y={b.y:.1f} cell={b.cell:.2f}", file=sys.stderr)
    feats = V.cell_features(f, b)
    seeds: dict[int, list] = {}
    for r, row in enumerate(LAYOUT_1800):
        for c, ch in enumerate(row):
            seeds.setdefault(LETTER[ch], []).append(feats[r, c])
    f = frame(9533)
    seeds[V.ACE] = [V.cell_features(f, geometry(f))[1, 1]]
    f = frame(280)
    fe = V.cell_features(f, b)
    seeds[V.EMPTY] = [fe[r, c] for r in range(8) for c in range(8)]
    cent = np.array([np.median(seeds[k], 0) for k in range(10)], np.float32)

    # gather settled cells across the video
    allf = []
    prev = None
    still = 0
    i = 300
    step = 2
    while i < n - 200:
        fr = frame(i)
        if fr is None:
            break
        sig = V.board_signature(fr, b)
        moving = prev is not None and V.changed_pixels(sig, prev) > 0.002
        prev = sig
        still = 0 if moving else still + 1
        if still == 4:
            allf.append(V.cell_features(fr, b).reshape(-1, 15))
            i += 30
            prev = None
            still = 0
            continue
        i += step
    F = np.concatenate(allf)
    for _ in range(3):
        d = np.abs(F[:, None] - cent[None]).sum(-1)
        lab = d.argmin(1)
        dist = d.min(1)
        for k in range(10):
            sel = F[(lab == k) & (dist < np.percentile(dist[lab == k], 90) if (lab == k).any() else False)]
            if len(sel) >= 5:
                cent[k] = np.median(sel, 0)
    d = np.abs(F[:, None] - cent[None]).sum(-1)
    lab, dist = d.argmin(1), d.min(1)
    srt = np.sort(d, 1)
    print(f"# {len(F)} settled cells; counts {np.bincount(lab, minlength=10).tolist()}", file=sys.stderr)
    print(f"# dist p50/p99/max {np.percentile(dist, 50):.3f} {np.percentile(dist, 99):.3f} "
          f"{dist.max():.3f}; min margin to 2nd {np.min(srt[:, 1] - srt[:, 0]):.3f}", file=sys.stderr)
    cd = np.abs(cent[:, None] - cent[None]).sum(-1) + np.eye(10) * 9
    print(f"# closest centroid pair distance {cd.min():.3f}", file=sys.stderr)
    print("CENTROIDS = np.array([")
    for k in range(10):
        print("    [" + ", ".join(f"{v:.3f}" for v in cent[k]) + f"],  # {V.NAMES[k]}")
    print("], dtype=np.float32)")
    np.save("calib_feats.npy", F)

    # ---- digits: segment the header on many frames, cluster glyph bitmaps
    glyphs = []
    for i in range(400, n - 300, 97):
        fr = frame(i)
        x0, y0, x1, y1 = V.header_region(b)
        m = fr[y0:y1, x0:x1, :3].astype(np.int16).mean(-1) > 170
        runs = [(a, c) for a, c in V._runs(m.any(0)) if (c - a + 1) >= b.cell * 0.05]
        for a, c in runs[-6:]:
            g = m[:, a:c + 1]
            ys = np.nonzero(g.any(1))[0]
            g = g[ys.min():ys.max() + 1]
            if g.shape[0] >= b.cell * 0.18:
                glyphs.append(V._area_resize(g, 14, 10))
    reps: list[np.ndarray] = []
    counts: list[int] = []
    for g in glyphs:
        for j, r in enumerate(reps):
            if np.abs(g - r).mean() < 0.08:
                counts[j] += 1
                break
        else:
            reps.append(g)
            counts.append(1)
    order = np.argsort(counts)[::-1]
    print("\n# digit glyph clusters (label them):")
    for j in order[:16]:
        bm = ["".join("#" if v > 0.5 else "." for v in row) for row in reps[j]]
        print(f"# count {counts[j]}")
        print("\n".join("#   " + r for r in bm))
    np.save("calib_glyphs.npy", np.array([reps[j] for j in order[:16]]))


if __name__ == "__main__":
    main(sys.argv[1])
