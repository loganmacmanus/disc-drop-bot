"""Rule and brain checks. Run: python -m unittest discover -s tests"""
import random
import unittest

from disc_bot import brain, rules, sim
from disc_bot.vision import ACE, BARBLAST

B = rules.BLOCK


def empty_board():
    # a board with no possible matches anywhere: a repeating pattern of 4 colours
    return [(r * 2 + c) % 4 if (r // 2 + c // 2) % 2 else B for r in range(8) for c in range(8)]


class Rules(unittest.TestCase):
    def test_plain_three(self):
        bd = [B] * 64
        bd[0:3] = [1, 1, 1]
        self.assertEqual(rules.find_matches(bd)[0], {0, 1, 2})

    def test_wildcard_needs_two_like_discs(self):
        bd = [B] * 64
        bd[0:3] = [1, ACE, 1]
        self.assertEqual(rules.find_matches(bd)[0], {0, 1, 2})
        bd[0:3] = [ACE, ACE, 1]
        self.assertEqual(rules.find_matches(bd)[0], set())
        bd[0:3] = [2, BARBLAST, 1]
        self.assertEqual(rules.find_matches(bd)[0], set())

    def test_ace_clears_column_when_matched_vertically(self):
        bd = [B] * 64
        bd[0], bd[8], bd[16] = 3, ACE, 3
        bd[24:32] = [0, 1, 2, 4, 5, 6, 0, 1]
        cleared, fired, lengths = rules.clear_step(bd)
        self.assertEqual(fired, 1)
        self.assertEqual(lengths, [3])
        self.assertTrue(all(bd[r * 8] == rules.HOLE for r in range(8)))
        self.assertEqual(bd[25], 1)   # the rest of row 3 is untouched

    def test_barblast_clears_its_neighbours(self):
        bd = [c % 7 for c in range(64)]
        bd[9], bd[10], bd[11] = 5, BARBLAST, 5
        bd[1], bd[2], bd[3], bd[17], bd[18], bd[19] = 0, 1, 2, 3, 4, 6
        cells, _, _ = rules.find_matches(bd)
        rules.clear_step(bd)
        for i in (1, 2, 3, 9, 10, 11, 17, 18, 19):
            self.assertEqual(bd[i], rules.HOLE, i)

    def test_line_lengths(self):
        bd = [B] * 64
        bd[0:5] = [1, 1, 1, 1, 2]
        lengths = []
        rules.find_matches(bd, lengths)
        self.assertEqual(lengths, [4])

    def test_gravity_and_unknown_refill(self):
        bd = [0] * 64
        bd[7 * 8] = rules.HOLE
        rules.gravity(bd, rules.Refill(None))
        self.assertEqual(bd[0], B)          # an unknown disc dropped in at the top

    def test_swap_must_make_a_match(self):
        bd = [B] * 64
        bd[0:4] = [1, 1, 2, 1]
        self.assertTrue(rules.swap_makes_match(bd, 2, 3))
        self.assertFalse(rules.swap_makes_match(bd, 0, 1))
        self.assertFalse(rules.swap_makes_match(bd, 3, 4))   # BLOCK never moves


class Brain(unittest.TestCase):
    def test_picks_a_legal_move(self):
        bd = sim.new_board(random.Random(3))
        ch = brain.choose(bd, random.Random(4), samples=4)
        self.assertIsNotNone(ch)
        self.assertIn((ch.a, ch.b), rules.valid_moves(bd))

    def test_no_moves(self):
        self.assertIsNone(brain.choose(empty_board(), random.Random(1), samples=2))

    def test_short_games_survive(self):
        for seed in (2, 5):
            r = sim.play_game(seed, max_moves=40, samples=4)
            self.assertGreater(r["score"], 0)


if __name__ == "__main__":
    unittest.main()
