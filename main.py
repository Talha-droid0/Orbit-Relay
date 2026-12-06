"""Desktop game for Josephus puzzle #141."""

import math
import random
import tkinter as tk
from tkinter import font, ttk

from sound import Sound
from josephus import Circle, halving

ROUND_SIZES = ((5, 7), (8, 13), (14, 23))
BACKGROUND = "#101827"
PANEL = "#101c34"
TEXT = "#f4f7fb"
MUTED = "#aebed2"
ACCENT = "#55e2bc"


class Game:
    """Manage predictions, queue playback, and the final comparison."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.timer = None
        self.audio = Sound()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.title("Orbit Relay | The Josephus Puzzle")
        root.geometry("920x760")
        root.minsize(780, 680)
        root.configure(bg=BACKGROUND)
        self.font_family = font.nametofont("TkDefaultFont").actual("family")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background=BACKGROUND)
        style.configure("TLabel", background=BACKGROUND, foreground=TEXT, font=(self.font_family, 11))
        style.configure("Title.TLabel", font=(self.font_family, 26, "bold"))
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("TButton", padding=(12, 7), background="#2c405b", foreground=TEXT)
        style.map("TButton", background=[("disabled", PANEL), ("active", "#3c5676")],
                  foreground=[("disabled", "#8597ad")])

        style.configure("Action.TButton", background=ACCENT, foreground=BACKGROUND,
                        font=(self.font_family, 10, "bold"))
        style.map("Action.TButton", background=[("active", "#8df3d7")])

        body = ttk.Frame(root, padding=(26, 20))
        body.pack(fill="both", expand=True)
        header = ttk.Frame(body)
        header.pack(fill="x")
        ttk.Label(header, text="Orbit Relay", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Restart", command=self.restart).pack(side="right")
        self.sound_button = ttk.Button(header, command=self.toggle_sound)
        self.sound_button.pack(side="right", padx=8)
        self.update_sound_label()
        ttk.Label(body, text="Start at satellite 1. Skip one, disconnect the next. Which satellite keeps the signal?",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 12))
        self.progress = tk.StringVar()
        style.configure("Score.TLabel", foreground=ACCENT, font=(self.font_family, 12, "bold"))
        ttk.Label(body, textvariable=self.progress, style="Score.TLabel").pack(anchor="w")
        self.board = tk.Canvas(body, background=PANEL, highlightthickness=0, height=300)
        self.board.pack(fill="both", expand=True, pady=(8, 0))
        self.board.bind("<Configure>", lambda event: self.draw())
        self.status = tk.StringVar()
        ttk.Label(body, textvariable=self.status).pack(anchor="w", pady=(10, 6))

        controls = ttk.Frame(body)
        controls.pack(fill="x", pady=(0, 8))
        self.guess = tk.StringVar()
        self.pick_controls = ttk.Frame(controls)
        self.pick_controls.pack(side="left")
        ttk.Label(self.pick_controls, text="Your pick").pack(side="left")
        self.guess_entry = ttk.Entry(self.pick_controls, width=4, textvariable=self.guess)
        self.guess_entry.pack(side="left", padx=8)
        self.guess_entry.bind("<Return>", lambda event: self.start())
        self.start_button = ttk.Button(self.pick_controls, text="Lock pick", style="Action.TButton", command=self.start)
        self.start_button.pack(side="left")
        self.hint_button = ttk.Button(self.pick_controls, text="Use hint", command=self.hint)
        self.hint_button.pack(side="left", padx=6)
        self.play_controls = ttk.Frame(controls)
        self.step_button = ttk.Button(self.play_controls, text="Next step", command=self.advance)
        self.step_button.pack(side="left")
        self.play_button = ttk.Button(self.play_controls, text="Play", command=self.toggle_play)
        self.play_button.pack(side="left", padx=8)
        self.next_button = ttk.Button(controls, style="Action.TButton", command=self.next_round)
        self.order = tk.StringVar()
        self.comparison = tk.StringVar()
        for variable in (self.order, self.comparison):
            label = ttk.Label(body, textvariable=variable, style="Muted.TLabel", justify="left")
            label.pack(fill="x", pady=(0, 6))
            label.bind("<Configure>", lambda event: event.widget.configure(wraplength=event.width))
        self.restart()

    def update_sound_label(self):
        self.sound_button.configure(text="Sound on" if self.audio.enabled else "Sound off")
        if not self.audio.available:
            self.sound_button.state(["disabled"])

    def toggle_sound(self):
        self.audio.enabled = not self.audio.enabled
        if self.audio.enabled:
            self.audio.play("lock")
        else:
            self.audio.stop()
        self.update_sound_label()

    def close(self):
        self.pause()
        self.audio.stop()
        self.root.destroy()

    def restart(self):
        self.audio.stop()
        self.round_index = 0
        self.score = 0
        self.new_circle()

    def new_circle(self):
        self.pause()
        low, high = ROUND_SIZES[self.round_index]
        self.n = random.randint(low, high)
        self.circle = Circle(self.n)
        self.prediction = None
        self.last_move = None
        self.eliminated = []
        self.removed = set()
        self.checkpoint = False
        self.bonus = 0
        self.used_hint = False
        self.start_button.configure(text="Lock pick")
        self.hint_button.pack(side="left", padx=6)
        self.guess.set("")
        self.play_controls.pack_forget()
        self.next_button.pack_forget()
        self.pick_controls.pack(side="left")
        self.hint_button.state(["!disabled"])
        self.status.set("Choose the last satellite online. Click a number or type your pick.")
        self.order.set("Survivor: 2 points (1 with hint)    ·    Bonus: predict the next disconnect at 4 left")
        self.comparison.set("")
        self.update_progress()
        self.draw()

    def update_progress(self):
        self.progress.set(f"Round {self.round_index + 1} of 3     ·     Score {self.score}     ·     Goal 3 points")

    def next_round(self):
        if self.round_index == len(ROUND_SIZES) - 1:
            self.restart()
        else:
            self.round_index += 1
            self.new_circle()

    def hint(self):
        self.used_hint = True
        self.hint_button.state(["disabled"])
        half = self.n // 2
        adjustment = "add 1" if self.n % 2 else "subtract 1"
        self.comparison.set(f"In the smaller circle of {half}, position {halving(half)} survives. "
                            f"Double that position and {adjustment}.")

    def select(self, position):
        if self.prediction is None or (self.checkpoint and position not in self.removed):
            self.guess.set(str(position))
            self.draw()

    def start(self):
        if self.prediction is not None and not self.checkpoint:
            return
        try:
            prediction = int(self.guess.get())
            if not 1 <= prediction <= self.n:
                raise ValueError
        except ValueError:
            self.status.set(f"Enter a whole prediction from 1 to {self.n}.")
            return
        if self.checkpoint:
            if prediction in self.removed:
                self.status.set("Pick one of the four satellites still online.")
                return
            self.checkpoint = False
            self.pick_controls.pack_forget()
            self.play_controls.pack(side="left")
            self.guess.set(str(self.prediction))
            self.advance()
            self.bonus = int(self.last_move.removed == prediction)
            self.score += self.bonus
            self.update_progress()
            self.comparison.set(f"Checkpoint: skipped {self.last_move.skipped}, disconnected "
                                f"{self.last_move.removed}. Your pick: {prediction}.  +{self.bonus} point.")
            self.audio.play("correct" if self.bonus else "miss")
            self.set_playback(True)
            if self.resume_after_checkpoint:
                self.toggle_play()
            return
        self.audio.play("lock")
        self.prediction = prediction
        self.pick_controls.pack_forget()
        self.play_controls.pack(side="left")
        self.order.set("Elimination order: —")
        self.comparison.set("")
        self.status.set(f"You chose {prediction}. Watch the count or pause to step through it.")
        self.set_playback(True)
        self.draw()
        self.toggle_play()

    def set_playback(self, enabled):
        for button in (self.step_button, self.play_button):
            button.state(["!disabled"] if enabled else ["disabled"])

    def advance(self):
        if self.prediction is None or self.checkpoint:
            return
        move = self.circle.step()
        if move is None:
            return
        self.last_move = move
        self.eliminated.append(move.removed)
        self.removed.add(move.removed)
        self.order.set("Elimination order: " + ", ".join(map(str, self.eliminated)))
        self.status.set(f"Step {len(self.eliminated)} · Skipped {move.skipped} · Removed {move.removed}"
                        f" · {self.circle.remaining} left")
        if self.circle.remaining == 4:
            self.resume_after_checkpoint = self.play_button.cget("text") == "Pause"
            self.pause()
            self.checkpoint = True
            self.audio.play("checkpoint")
            self.play_controls.pack_forget()
            self.pick_controls.pack(side="left")
            self.hint_button.pack_forget()
            self.start_button.configure(text="Check answer")
            self.guess.set("")
            self.guess_entry.focus_set()
            self.status.set(f"Bonus point! Count from {self.circle.front}. Which satellite disconnects next?")
            self.draw()
        elif self.circle.survivor is not None:
            self.finish()
        else:
            self.draw()

    def finish(self):
        self.pause()
        self.set_playback(False)
        survivor = self.circle.survivor
        won = self.prediction == survivor
        points = (1 if self.used_hint else 2) if won else 0
        self.audio.play("correct" if won else "miss")
        self.score += points
        self.update_progress()
        result = f"Position {survivor} survives. Your pick: {self.prediction}.  Pick +{points}  |  Checkpoint +{self.bonus}"
        final = self.round_index == len(ROUND_SIZES) - 1
        if final:
            result += "  You won the game!" if self.score >= 3 else "  Game over. Try for 3 points!"
        self.status.set(result)
        self.play_controls.pack_forget()
        self.next_button.configure(text="Play again" if final else "Next round")
        self.next_button.pack(side="left")
        calls = []
        answer = halving(self.n, trace=calls)
        chain = " → ".join(map(str, calls))
        self.comparison.set(f"Queue: {len(self.eliminated)} eliminations.   "
                            f"Halving: {chain} ({len(calls)} calls).   Both give {answer}.")
        self.draw()

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.play_button.configure(text="Play")
        self.step_button.state(["!disabled"])

    def toggle_play(self):
        if self.timer is not None:
            self.pause()
        else:
            self.play_button.configure(text="Pause")
            self.step_button.state(["disabled"])
            self.timer = self.root.after(420, self.tick)

    def tick(self):
        self.timer = None
        self.advance()
        if self.circle.survivor is None and not self.checkpoint:
            self.timer = self.root.after(420, self.tick)

    def draw(self):
        board = self.board
        board.delete("all")
        width, height = board.winfo_width(), board.winfo_height()
        cx, cy = width / 2, height / 2
        radius = max(10, min(cx, cy) - 30)
        dot = min(21, max(8, radius * math.pi / self.n * 0.86))
        # Fixed stars keep the background steady while the queue advances.
        for i in range(52):
            x = width * ((i * 379 + 67) % 997) / 997
            y = height * ((i * i * 17 + 53) % 991) / 991
            size = 2 if i % 6 == 0 else 1
            board.create_oval(x, y, x + size, y + size, fill="#7188ae", outline="")
        core = radius * 0.47
        board.create_oval(cx-core, cy-core, cx+core, cy+core, fill="#192e49", outline="#274666")
        board.create_arc(cx-core-5, cy-core-5, cx+core+5, cy+core+5,
                         start=110, extent=125, style="arc", width=2, outline="#398187")
        board.create_oval(cx-radius, cy-radius, cx+radius, cy+radius, outline="#42516b")
        if self.last_move and not self.circle.survivor:
            # Follow the queue across gaps left by disconnected satellites.
            start = 90 - (self.last_move.skipped - 1) * 360 / self.n
            span = (self.last_move.removed - self.last_move.skipped) % self.n
            board.create_arc(cx-radius, cy-radius, cx+radius, cy+radius, start=start,
                             extent=-span * 360 / self.n, style="arc", outline="#ffb785", width=3)
        survivor = self.circle.survivor
        title = f"Position {survivor}" if survivor else f"{self.circle.remaining} left"
        subtitle = "Signal secured" if survivor else f"Count from {self.circle.front}"
        if self.checkpoint:
            title, subtitle = "Signal check", f"Skip {self.circle.front}. Who is next?"
        board.create_text(cx, cy - 10, text=title, fill=TEXT,
                          font=(self.font_family, 26, "bold"))
        board.create_text(cx, cy + 22, text=subtitle, fill=MUTED, font=(self.font_family, 11))
        for position in range(1, self.n + 1):
            angle = 2 * math.pi * (position - 1) / self.n - math.pi / 2
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            fill, ink = "#344866", TEXT
            if position in self.removed:
                fill, ink = "#202e45", MUTED
                if self.last_move and position == self.last_move.removed:
                    fill, ink = "#f69b92", BACKGROUND
            elif self.prediction is not None and position == self.circle.survivor:
                fill, ink = ACCENT, BACKGROUND
            if position == self.circle.front and not survivor:
                board.create_oval(x-dot-4, y-dot-4, x+dot+4, y+dot+4, outline="#ffd27d", width=2)
            if position not in self.removed:
                for side in (-1, 1):
                    wing = x + side * dot
                    board.create_rectangle(wing-4, y-dot*0.45, wing+4, y+dot*0.45,
                                           fill="#6b98ba", outline="#a7c8dd")
            selected = str(position) == self.guess.get()
            outline = ACCENT if selected else fill
            tag = f"position-{position}"
            board.create_oval(x-dot, y-dot, x+dot, y+dot, fill=fill, outline=outline, width=3, tags=tag)
            board.create_text(x, y, text=str(position), fill=ink,
                              font=(self.font_family, min(12, int(dot)), "bold"), tags=tag)
            if self.prediction is None or (self.checkpoint and position not in self.removed):
                board.tag_bind(tag, "<Button-1>", lambda event, p=position: self.select(p))


def main():
    root = tk.Tk()
    Game(root)
    root.mainloop()


if __name__ == "__main__":
    main()
