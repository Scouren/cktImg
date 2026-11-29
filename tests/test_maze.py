"""The wire maze on a net it cannot route: it says so after a bounded search.

Oracle: the answer is known by construction (a pin walled in by blocks has no wire), and the
cost bound is the CHECK expansions at which a search first asks whether its target is reachable
at all, not the 40000 it used to spend emptying the open side of the wall.
"""
import unittest
from cktimg.maze import Maze, CELL, CHECK, LIMIT


def walled(wall):
    """Two pins of net "a" 600 px apart on an open 60x60 cell grid; the right one is enclosed
    by blocks when `wall`."""
    m = Maze()
    m.block(0, 0, 0, 0)                              # the grid's corners
    m.block(600, 600, 600, 600)
    m.pin("a", 100, 300, 1, 0)
    m.pin("a", 400, 300, -1, 0)
    if wall:
        m.block(360, 260, 440, 260)
        m.block(360, 340, 440, 340)
        m.block(360, 260, 360, 340)
        m.block(440, 260, 440, 340)
        m.block(420, 300, 420, 300)                  # a block in the way of the pin's own cell: pins stay reachable
    return m


class Unroutable(unittest.TestCase):
    def test_a_walled_in_pin_is_left_unjoined_after_a_bounded_search(self):
        m = walled(True)
        groups = m.connect("a", [(100, 300), (400, 300)])
        self.assertEqual(sorted(len(g) for g in groups), [1, 1])     # two pieces: a name must join them
        self.assertEqual(m.segments("a"), [])
        self.assertLess(m.spent, 6 * CHECK)
        self.assertLess(CHECK, LIMIT // 4)

    def test_the_same_nets_without_the_wall_join(self):
        m = walled(False)
        self.assertEqual(len(m.connect("a", [(100, 300), (400, 300)])), 1)
        self.assertTrue(m.segments("a"))


if __name__ == "__main__":
    unittest.main()
