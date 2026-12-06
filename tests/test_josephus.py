import unittest

from josephus import Circle, Elimination, halving, simulate


class JosephusTests(unittest.TestCase):
    def test_report_examples(self):
        expected = [1, 1, 3, 1, 3, 5, 7, 1, 3, 5, 7, 9, 11, 13, 15]
        for n, survivor in enumerate(expected, 1):
            with self.subTest(n=n):
                self.assertEqual(simulate(n), survivor)
                self.assertEqual(halving(n), survivor)

    def test_queue_steps(self):
        circle = Circle(7)
        self.assertIsNone(circle.survivor)
        observed = [circle.step() for _ in range(6)]
        self.assertEqual(observed, [
            Elimination(1, 2), Elimination(3, 4), Elimination(5, 6),
            Elimination(7, 1), Elimination(3, 5), Elimination(7, 3),
        ])
        self.assertEqual(circle.remaining, 1)
        self.assertEqual(circle.survivor, 7)
        self.assertIsNone(circle.step())

    def test_single_position(self):
        self.assertEqual(Circle(1).survivor, 1)
        self.assertIsNone(Circle(1).step())

    def test_invalid_input(self):
        for solver in (Circle, simulate, halving):
            for value in (0, -1, 2.0, True, "", None):
                with self.subTest(solver=solver.__name__, value=value):
                    with self.assertRaises(ValueError):
                        solver(value)

    def test_agreement_with_closed_formula(self):
        for n in range(1, 3000):
            expected = 2 * (n - (1 << (n.bit_length() - 1))) + 1
            with self.subTest(n=n):
                self.assertEqual(simulate(n), expected)
                self.assertEqual(halving(n), expected)

    def test_large_circles(self):
        self.assertEqual(simulate(1_000_000), 951425)
        self.assertEqual(halving(1_000_000), 951425)
        self.assertEqual(halving(2**1200 + 4), 9)
