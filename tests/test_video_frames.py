"""Vision checks against frames of a local recording (never committed: it shows usernames).
Set DISCDROP_VIDEO to the recording's path; the test is skipped otherwise.
Expected values were read off the owner's 2026-11-25 recording by eye."""
import os
import unittest

try:
    import cv2
except ImportError:  # opencv is dev-only
    cv2 = None

from disc_bot import vision as V

VIDEO = os.environ.get("DISCDROP_VIDEO", "")

FRAME_1800 = ["CGVWSWWC", "SSCGCCVF", "VRRSFWGB", "FVWGFFRW",
              "SFVFCSFV", "WRFRFVFR", "SSCCSSRV", "GFVWFSRW"]
LETTER = {"W": V.WAVE, "V": V.VORTEX, "C": V.COMPASS, "S": V.STAR, "R": V.CRESCENT,
          "F": V.FIRE, "G": V.WEB, "B": V.BARBLAST}


@unittest.skipUnless(cv2 is not None and os.path.exists(VIDEO), "no recording")
class Frames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cap = cv2.VideoCapture(VIDEO)

    def frame(self, i, scale=1.0):
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = self.cap.read()
        self.assertTrue(ok)
        if scale != 1.0:
            f = cv2.resize(f, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        return f

    def test_board_and_discs(self):
        for scale in (1.0, 0.6):
            f = self.frame(1800, scale)
            b = V.find_board(f)
            self.assertIsNotNone(b)
            self.assertAlmostEqual(b.cell, 117.75 * scale, delta=1.5)
            codes, _ = V.read_grid(f, b)
            want = [[LETTER[ch] for ch in row] for row in FRAME_1800]
            self.assertEqual(codes.tolist(), want)

    def test_scores(self):
        for i, score in ((320, 0), (1800, 8800), (9540, 24900), (13100, 56200)):
            f = self.frame(i)
            self.assertEqual(V.read_score(f, V.find_board(f)), score)

    def test_ace(self):
        f = self.frame(9533)
        codes, _ = V.read_grid(f, V.find_board(f))
        self.assertEqual(codes[1, 1], V.ACE)

    def test_no_board_in_the_world(self):
        self.assertIsNone(V.find_board(self.frame(0)))
        self.assertIsNone(V.find_board(self.frame(13300)))

    def test_quit_button(self):
        f = self.frame(1800)
        x, y = V.find_quit(f, V.find_board(f))
        self.assertAlmostEqual(x, 1506, delta=12)
        self.assertAlmostEqual(y, 800, delta=12)


if __name__ == "__main__":
    unittest.main()
