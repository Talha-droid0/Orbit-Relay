import tkinter as tk
import unittest
from unittest.mock import patch

from josephus import halving
from main import Game, ROUND_SIZES


class GuiTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable ({exc})")
        self.addCleanup(self.root.destroy)
        self.game = Game(self.root)
        self.game.audio.enabled = False
        self.root.update()

    def finish_round(self, pick):
        game = self.game
        game.select(pick)
        game.start_button.invoke()
        game.play_button.invoke()  # Pause automatic playback before manual stepping.
        while game.circle.remaining > 1:
            if game.checkpoint:
                game.select(game.circle.front)  # The skipped satellite cannot be the next removal.
                game.start_button.invoke()
            else:
                game.step_button.invoke()

    def test_click_and_score(self):
        with patch("main.random.randint", return_value=7):
            self.game.restart()
        board = self.game.board
        x, y = board.coords(board.find_withtag("position-7")[-1])
        board.event_generate("<Motion>", x=int(x), y=int(y))
        board.event_generate("<Button-1>", x=int(x), y=int(y))
        self.assertEqual(self.game.guess.get(), "7")
        self.finish_round(7)
        self.assertEqual(self.game.eliminated, [2, 4, 6, 1, 5, 3])
        self.assertIn("7 → 3 → 1", self.game.comparison.get())
        self.assertEqual(self.game.score, 2)

    def test_three_hinted_correct_answers_win(self):
        game = self.game
        for low, high in ROUND_SIZES:
            self.assertTrue(low <= game.n <= high)
            game.hint_button.invoke()
            self.assertTrue(game.hint_button.instate(["disabled"]))
            self.finish_round(halving(game.n))
            if game.round_index < 2:
                game.next_button.invoke()
        self.assertIn("You won", game.status.get())
        self.assertEqual(game.score, 3)
        game.next_button.invoke()
        self.assertEqual((game.score, game.round_index), (0, 0))

    def test_losing_and_replay(self):
        game = self.game
        for round_number in range(3):
            self.finish_round(2)  # Always the first position removed.
            if round_number < 2:
                game.next_button.invoke()
        self.assertIn("Game over", game.status.get())
        self.assertEqual(game.score, 0)

    def test_checkpoint_bonus_and_restart(self):
        game = self.game
        with patch("main.random.randint", return_value=7):
            game.restart()
        game.select(7)
        game.start()
        game.pause()
        for _ in range(3):
            game.advance()
        self.assertTrue(game.checkpoint)
        self.assertEqual(game.circle.front, 7)
        game.guess.set("2")
        game.start()
        self.assertTrue(game.checkpoint)
        game.select(1)
        game.start()
        self.assertEqual(game.score, 1)
        self.assertEqual(game.last_move.removed, 1)
        self.assertIsNone(game.timer)
        game.restart()
        self.assertFalse(game.checkpoint)
        self.assertEqual(game.score, 0)

    def test_automatic_checkpoint_pauses_and_resumes(self):
        game = self.game
        with patch("main.random.randint", return_value=5):
            game.restart()
        game.select(3)
        game.start()
        self.root.after(750, self.root.quit)
        self.root.mainloop()
        self.assertTrue(game.checkpoint)
        self.assertIsNone(game.timer)
        game.select(4)
        game.start()
        self.assertIsNotNone(game.timer)
        self.assertEqual(game.score, 1)
        game.restart()

    def test_invalid_entries(self):
        for value in ("", "abc", "0", "41"):
            self.game.guess.set(value)
            self.game.start_button.invoke()
            self.assertIsNone(self.game.prediction)
            self.assertIsNone(self.game.timer)

    def test_timer_and_restart(self):
        game = self.game
        game.select(1)
        game.start_button.invoke()
        self.root.after(550, self.root.quit)
        self.root.mainloop()
        self.assertTrue(game.eliminated)
        game.restart()
        self.root.after(550, self.root.quit)
        self.root.mainloop()
        self.assertIsNone(game.timer)
        self.assertEqual(game.eliminated, [])
