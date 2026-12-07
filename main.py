"""Desktop game for Josephus puzzle #141."""

import math
import random
from time import monotonic
import tkinter as tk
from tkinter import font, ttk

try:
    from sound import Sound # type: ignore
except ModuleNotFoundError as error:
    if error.name != "sound":
        raise

    class Sound:
        """Silent fallback for installations without the optional audio module."""
        enabled = available = False

        def play(self, cue):
            """Ignore audio cues when sound is unavailable."""

        def stop(self):
            """No playback needs stopping in silent mode."""

from josephus import Circle, halving

ROUND_SIZES = ((5, 7), (8, 13), (14, 23))
STEP_MS = 420
HANDOFF_SECONDS = 0.40
BACKGROUND = "#101925"
PANEL = "#14243a"
TEXT = "#f4f7fb"
MUTED = "#aebed2"
ACCENT = "#72edd5"


class Game:
    """Manage predictions, queue playback, and the final comparison."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.timer = None
        self.frame_timer = None
        self.point_popups = []
        self.pulse_start = 0.0
        self.audio = Sound()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.title("Orbit Relay | The Josephus Puzzle")
        root.geometry("1080x760")
        root.minsize(780, 680)
        root.configure(bg=BACKGROUND)
        self.font_family = font.nametofont("TkDefaultFont").actual("family")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TFrame", background=BACKGROUND)
        style.configure("TLabel", background=BACKGROUND, foreground=TEXT, font=(self.font_family, 11))
        style.configure("Title.TLabel", font=(self.font_family, 26, "bold"))
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("TButton", borderwidth=0, padding=(12, 8), background="#263a50", foreground=TEXT)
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
        ttk.Button(header, text="How to play", command=self.show_help).pack(side="right", padx=4)
        self.sound_button = ttk.Button(header, command=self.toggle_sound)
        self.sound_button.pack(side="right", padx=8)
        self.update_sound_label()
        ttk.Label(body, text="Start at 1 and count clockwise. Skip one online satellite, disconnect the next, and repeat.",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 12))
        deck = ttk.Frame(body)
        deck.pack(fill="both", expand=True, pady=(4, 4))
        side = tk.Frame(deck, bg=PANEL, width=252)
        side.pack(side="right", fill="y", padx=(12, 0))
        side.pack_propagate(False)
        self.progress = tk.StringVar()
        self.survivor_score = tk.StringVar()
        self.checkpoint_score = tk.StringVar()
        for heading, value, color, size in (
                ("GAME SCORE", self.progress, ACCENT, 17),
                ("SURVIVOR PICK", self.survivor_score, "#cab5ff", 13),
                ("CHECKPOINT BONUS", self.checkpoint_score, "#ffce91", 13)):
            card = tk.Frame(side, bg=PANEL)
            card.pack(fill="x", padx=16, pady=(14, 0))
            tk.Label(card, text=heading, fg=MUTED, bg=PANEL,
                     font=(self.font_family, 10, "bold")).pack(anchor="w")
            tk.Label(card, textvariable=value, wraplength=215, justify="left", fg=color,
                     bg=PANEL, font=(self.font_family, size, "bold")).pack(anchor="w", pady=(3, 8))
            tk.Frame(card, bg="#30445b", height=1).pack(fill="x")
        for color, label in (("#ffd27d", "Ring: count starts here"), ("#ff96b5", "Just disconnected"),
                             ("#8290a5", "Offline"), (ACCENT, "Survivor"), ("#b49aff", "Your pick")):
            row = tk.Frame(side, bg=PANEL)
            row.pack(fill="x", padx=18, pady=(5, 0))
            tk.Frame(row, bg=color, width=10, height=4).pack(side="left", padx=(0, 10))
            tk.Label(row, text=label, bg=PANEL, fg=TEXT, font=(self.font_family, 10)).pack(side="left")

        self.board = tk.Canvas(deck, background="#0b1527", highlightthickness=1,
                               highlightbackground="#30445b", height=365)
        self.board.pack(side="left", fill="both", expand=True)
        self.board.bind("<Configure>", lambda event: self.draw())
        self.status = tk.StringVar()
        style.configure("Readout.TLabel", font=(self.font_family, 13))
        status_label = ttk.Label(body, textvariable=self.status, style="Readout.TLabel")
        status_label.pack(fill="x", pady=(8, 6))
        status_label.bind("<Configure>", lambda e: e.widget.configure(wraplength=e.width))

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
        self.practice = ttk.Button(self.pick_controls, text="Watch a practice round", command=lambda: self.show_help(True))
        self.play_controls = ttk.Frame(controls)
        self.step_button = ttk.Button(self.play_controls, text="Next step", command=self.advance)
        self.step_button.pack(side="left")
        self.play_button = ttk.Button(self.play_controls, text="Play", command=self.toggle_play)
        self.play_button.pack(side="left", padx=8)
        self.next_button = ttk.Button(controls, style="Action.TButton", command=self.next_round)
        self.order = tk.StringVar()
        self.comparison = tk.StringVar()
        self.online = tk.StringVar()
        for variable in (self.online, self.order, self.comparison):
            label = ttk.Label(body, textvariable=variable, style="Readout.TLabel", justify="left")
            label.pack(fill="x", pady=(0, 6))
            label.bind("<Configure>", lambda event: event.widget.configure(wraplength=event.width))
        self.restart()
        root.after(100, self.show_help)

    def show_help(self, practice=False):
        """Open the rules or a separate, unscored five-satellite walkthrough."""
        playing = self.timer is not None
        if playing:
            self.pause()
        dialog = tk.Toplevel(self.root)
        dialog.title("Practice round" if practice else "How to play")
        dialog.transient(self.root)
        panel = ttk.Frame(dialog, padding=22)
        panel.pack(fill="both", expand=True)
        title = "Practice with 5 satellites" if practice else "How to play"
        ttk.Label(panel, text=title, style="Title.TLabel").pack(anchor="w")
        rules = ("1. Start at 1. Skip the first online satellite.\n"
                 "2. Moving clockwise, disconnect the next online satellite.\n"
                 "3. Continue from the next online satellite until only one remains.")
        ttk.Label(panel, text=rules, style="Readout.TLabel").pack(anchor="w", pady=12)
        example = tk.StringVar(dialog)
        demo = Circle(5)
        if not practice:
            for heading, description in (
                    ("Before the count: pick the survivor", "Choose the satellite you think will stay online last. "
                     "Locking it saves your answer. When the round ends, a correct pick earns 2 points, or 1 if you used a hint."),
                    ("At four left: predict one move", "The yellow ring marks the satellite to skip. Look clockwise "
                     "for the next online satellite and choose it. A correct answer adds 1 point immediately."),
                    ("How to win", "A miss earns 0 and costs nothing. The two picks score independently. "
                     "Collect at least 3 points across three rounds. If you reach 3 early, keep playing for up to 9.")):
                ttk.Label(panel, text=heading, font=(self.font_family, 13, "bold"), foreground=ACCENT).pack(anchor="w")
                ttk.Label(panel, text=description, wraplength=540, style="Readout.TLabel").pack(anchor="w", pady=(2, 8))
        def step():
            """Advance the practice queue without touching the scored circle."""
            move = demo.step()
            if move:
                message = f"Skipped {move.skipped}, then disconnected {move.removed}."
                if demo.remaining == 1:
                    message += f" Satellite {demo.survivor} survives."
                    next_step.state(["disabled"])
                else:
                    message += f" Count next from {demo.front}."
                example.set(message)
        if practice:
            example.set("Online: 1, 2, 3, 4, 5. Count from 1. No points in practice.")
        else:
            example.set("Example with 5: pick 3 to survive. After 2 goes offline, skip 3 and pick 4 to disconnect (+1 now). Then 1 and 5 go offline. Your original pick, 3, survives (+2 at the end without a hint).")
        ttk.Label(panel, textvariable=example, wraplength=510, style="Readout.TLabel").pack(anchor="w")
        def dismiss():
            """Return control to the game and resume paused playback."""
            dialog.destroy()
            if playing:
                self.toggle_play()
        actions = ttk.Frame(panel)
        actions.pack(anchor="e", pady=(14, 0))
        if practice:
            next_step = ttk.Button(actions, text="Next step", command=step)
            next_step.pack(side="left", padx=6)
        done = ttk.Button(actions, text="Got it", command=dismiss, style="Action.TButton")
        done.pack(side="left")
        dialog.protocol("WM_DELETE_WINDOW", dismiss)
        dialog.bind("<Escape>", lambda event: dismiss())
        dialog.wait_visibility()
        dialog.grab_set()
        done.focus_set()

    def online_labels(self):
        """List active labels in their original clockwise order."""
        return ", ".join(str(i) for i in range(1, self.n + 1) if i not in self.removed)

    def shortcut(self):
        """Explain the power-of-two solution for this circle."""
        power = 1 << (self.n.bit_length() - 1)
        return (f"Biggest power of 2 at or below {self.n} is {power}. "
                f"({self.n} - {power}) x 2 + 1 = {2 * (self.n - power) + 1}.")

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
        self.clear_effects()
        self.pause()
        self.audio.stop()
        self.root.destroy()

    def restart(self):
        self.audio.stop()
        self.round_index = 0
        self.score = 0
        self.new_circle()

    def new_circle(self):
        self.clear_effects()
        self.pause()
        low, high = ROUND_SIZES[self.round_index]
        self.n = random.randint(low, high)
        self.circle = Circle(self.n)
        self.prediction = None
        self.last_move = None
        self.eliminated = []
        self.removed = set()
        self.online.set("Online: " + self.online_labels())
        self.practice.pack_forget()
        if self.round_index == 0:
            self.practice.pack(side="left", padx=4)
        self.checkpoint = False
        self.bonus = 0
        self.used_hint = False
        self.survivor_score.set("Choose a satellite")
        self.checkpoint_score.set("Opens at 4 online")
        self.start_button.configure(text="Lock pick")
        self.hint_button.pack(side="left", padx=6)
        self.guess.set("")
        self.play_controls.pack_forget()
        self.next_button.pack_forget()
        self.pick_controls.pack(side="left")
        self.hint_button.state(["!disabled"])
        self.status.set(f"Round {self.round_index + 1} of 3. Which satellite will survive? Choose one, then lock your pick.")
        self.order.set("First, pick the survivor. Later, predict one disconnect for a separate bonus.")
        self.comparison.set("")
        self.update_progress()
        self.draw()

    def update_progress(self):
        goal = "Goal reached" if self.score >= 3 else f"{3 - self.score} to goal"
        self.progress.set(f"{self.score} pts | {goal}")

    def next_round(self):
        if self.round_index == len(ROUND_SIZES) - 1:
            self.restart()
        else:
            self.round_index += 1
            self.new_circle()

    def hint(self):
        self.used_hint = True
        self.survivor_score.set("Hint used | 1 point possible")
        self.hint_button.state(["disabled"])
        half = self.n // 2
        adjustment = "add 1" if self.n % 2 else "subtract 1"
        parity = "odd" if self.n % 2 else "even"
        smaller = halving(half)
        self.comparison.set(f"Half of {self.n}, rounded down, is {half}. Satellite {smaller} survives "
                            f"in a circle of {half}. Double {smaller} and {adjustment} because "
                            f"{self.n} is {parity}, giving {halving(self.n)}.\n{self.shortcut()}")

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
            move = self.last_move
            assert move is not None
            self.bonus = int(move.removed == prediction)
            self.checkpoint_score.set(f"+{self.bonus} | you picked #{prediction}")
            self.award(self.bonus, "Checkpoint")
            self.update_progress()
            self.comparison.set(f"Checkpoint: skipped {move.skipped}, disconnected "
                                f"{move.removed}. Your pick: {prediction}.  +{self.bonus} point.")
            self.audio.play("correct" if self.bonus else "miss")
            self.set_playback(True)
            if self.resume_after_checkpoint:
                self.toggle_play()
            return
        self.practice.pack_forget()
        self.audio.play("lock")
        self.prediction = prediction
        self.survivor_score.set(f"#{prediction} | pending until end")
        self.pick_controls.pack_forget()
        self.play_controls.pack(side="left")
        self.order.set("Elimination order: none yet")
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
        self.pulse_start = monotonic()
        self.eliminated.append(move.removed)
        self.removed.add(move.removed)
        self.order.set("Elimination order: " + ", ".join(map(str, self.eliminated)))
        self.online.set("Online: " + self.online_labels())
        self.status.set(f"Skipped {move.skipped}, then disconnected {move.removed}.")
        if self.circle.remaining == 4:
            self.resume_after_checkpoint = self.play_button.cget("text") == "Pause"
            self.pause()
            self.checkpoint = True
            self.checkpoint_score.set("Answer now for 1 point")
            self.audio.play("checkpoint")
            self.play_controls.pack_forget()
            self.pick_controls.pack(side="left")
            self.hint_button.pack_forget()
            self.start_button.configure(text="Check answer")
            self.guess.set("")
            self.guess_entry.focus_set()
            self.status.set(f"4 satellites left: {self.online_labels()}. We skip {self.circle.front}. Which online satellite disconnects next?")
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
        self.survivor_score.set(f"+{points} | you picked #{self.prediction}")
        self.award(points, "Survivor")
        self.update_progress()
        result = (f"Round {self.round_index + 1} complete. Satellite {survivor} survives. "
                  f"You earned {points + self.bonus} this round: {points} for the survivor and {self.bonus} for the checkpoint.")
        final = self.round_index == len(ROUND_SIZES) - 1
        if final:
            result += "  You won the game!" if self.score >= 3 else "  Game over. Try for 3 points!"
        self.status.set(result)
        self.play_controls.pack_forget()
        self.next_button.configure(text="Play again" if final else f"Start round {self.round_index + 2}")
        self.next_button.pack(side="left")
        self.comparison.set(f"Why {survivor} survived\n{self.shortcut()}")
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
            self.timer = self.root.after(STEP_MS, self.tick)

    def tick(self):
        self.timer = None
        self.advance()
        if self.circle.survivor is None and not self.checkpoint:
            self.timer = self.root.after(STEP_MS, self.tick)

    def clear_effects(self):
        """Cancel visual callbacks when leaving a round."""
        if self.frame_timer is not None:
            self.root.after_cancel(self.frame_timer)
            self.frame_timer = None
        self.point_popups.clear()
        self.pulse_start = 0.0

    def award(self, points, reason):
        """Credit points immediately and stagger a small receipt for each point."""
        self.score += points
        now = monotonic()
        for i in range(points):
            self.point_popups.append((now + i * 0.24, reason))

    def animate(self):
        """Redraw only transient effects between queue steps."""
        self.frame_timer = None
        self.draw_effects()

    def draw_effects(self):
        """Show the outgoing pulse, orbital handoff and nonblocking score receipts."""
        board = self.board
        board.delete("effect")
        now = monotonic()
        t = (now - self.pulse_start) / HANDOFF_SECONDS
        cx, cy = board.winfo_width() / 2, board.winfo_height() / 2
        radius = max(10, min(cx, cy) - 30)
        active = 0 <= t < 1 and self.last_move is not None
        if active and self.last_move is not None:
            removed = self.last_move.removed
            angle = math.tau * (removed - 1) / self.n - math.pi / 2
            x, y = cx + radius * math.cos(angle), cy + radius * math.sin(angle)
            spread = 6 + t * 24
            for k in range(4):
                a = math.pi / 4 + k * math.pi / 2
                dx, dy = math.cos(a), math.sin(a)
                board.create_line(x + spread*dx, y + spread*dy, x + (spread+5)*dx,
                                  y + (spread+5)*dy, fill="#eb94ae", tags="effect")
            # Trace the handoff along the inner track to the new front.
            span = (self.circle.front - removed) % self.n
            for delay, size, color in ((0.14, 2, "#447c92"), (0.07, 3, "#69bec0"), (0, 4, "#c2ffea")):
                a = angle + math.tau * span / self.n * max(0, t-delay)
                x, y = cx + (radius-22)*math.cos(a), cy + (radius-22)*math.sin(a)
                board.create_oval(x-size, y-size, x+size, y+size, fill=color, outline="", tags="effect")
        self.point_popups = [(start, label) for start, label in self.point_popups if now-start < 1.65]
        for row, (start, label) in enumerate(self.point_popups):
            age = now - start
            if age < 0:
                continue
            right = board.winfo_width() - 12
            top = 12 + row * 36 + 6 * max(0, 1-age*6)
            board.create_rectangle(right-148, top, right, top+29, fill="#193b40",
                                   outline="#407b76", tags="effect")
            board.create_text(right-129, top+15, text="+1", fill=ACCENT,
                              font=(self.font_family, 13, "bold"), tags="effect")
            board.create_text(right-101, top+15, anchor="w", text=label, fill=TEXT,
                              font=(self.font_family, 11), tags="effect")
        if (active or self.point_popups) and self.frame_timer is None:
            self.frame_timer = self.root.after(32, self.animate)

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
        board.create_text(16, 14, anchor="nw", text=f"ROUND  {self.round_index + 1} / 3",
                          fill="#91c7d8", font=(self.font_family, 10, "bold"))
        board.create_text(16, 36, anchor="nw", text="Count clockwise", fill=MUTED)
        board.create_oval(cx-radius, cy-radius, cx+radius, cy+radius,
                          outline="#42516b", tags="orbit")
        survivor = self.circle.survivor
        title = f"Position {survivor}" if survivor else f"{self.circle.remaining} left"
        subtitle = "Signal secured" if survivor else f"Count from {self.circle.front}"
        if self.checkpoint:
            title, subtitle = "Signal check", f"Skip {self.circle.front}. Who is next?"
        board.create_text(cx, cy-10, text=title, fill=TEXT,
                          font=(self.font_family, 22, "bold"))
        board.create_text(cx, cy+20, text=subtitle, fill=MUTED,
                          font=(self.font_family, 10))
        for position in range(1, self.n + 1):
            angle = 2 * math.pi * (position - 1) / self.n - math.pi / 2
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            fill, ink = "#344866", TEXT
            if position in self.removed:
                fill, ink = "#202e45", MUTED
                if self.last_move and position == self.last_move.removed:
                    fill, ink = "#ff96b5", BACKGROUND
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
            outline = "#b49aff" if selected else fill
            tag = f"position-{position}"
            board.create_oval(x-dot, y-dot, x+dot, y+dot, fill=fill, outline=outline, width=3, tags=tag)
            board.create_text(x, y, text=str(position), fill=ink,
                              font=(self.font_family, min(12, int(dot)), "bold"), tags=tag)
            if self.prediction is None or (self.checkpoint and position not in self.removed):
                board.tag_bind(tag, "<Button-1>", lambda event, p=position: self.select(p))
        self.draw_effects()


def main():
    root = tk.Tk()
    Game(root)
    root.mainloop()


if __name__ == "__main__":
    main()