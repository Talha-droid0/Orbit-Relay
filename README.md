# Orbit Relay — The Josephus Puzzle

A Python desktop game for Design and Analysis of Algorithms, Assignment #4. It develops the solution from Assignment #3 into a playable version of **The Josephus Problem**, Puzzle #141 in *Algorithmic Puzzles* by Anany and Maria Levitin (Oxford University Press, 2011).

## Problem and objectives

Place positions numbered 1 through n around a circle. Start by counting position 1, skip it, and eliminate position 2. Keep skipping one active position and eliminating the next until a single position remains. Given a positive integer n, find the original label J(n) of that survivor.

Each position is a satellite. Predict which satellite will keep its signal, then follow the queue as satellites disconnect. When four remain, read the board and predict the next disconnect for a bonus point.

## Installation and play

Use **Python 3.10 or newer** with Tkinter. The project uses the Python standard library and needs no pip packages.

- **macOS:** Install Python from [python.org](https://www.python.org/downloads/macos/) and run `python3 main.py` from the project directory.
- **Windows:** Install Python from [python.org](https://www.python.org/downloads/windows/) with its Tcl/Tk and IDLE component. Run `py -3 main.py` from the project directory.
- **Linux:** Install your distribution's Tkinter package if needed (for example, `python3-tk` on Debian or Ubuntu). Run `python3 main.py` in a graphical session.

To check Tkinter, run `python3 -m tkinter` on macOS or Linux, or `py -3 -m tkinter` on Windows. A small Tk window should appear.

1. Play three rounds. Each circle grows, with 5–7, 8–13, then 14–23 positions.
2. Click a position or type its number and choose **Lock pick**. A correct pick earns two points. Choose **Use hint** to see the smaller circle's survivor and how to map it back. A correct hinted pick earns one point.
3. Follow the amber ring showing the next satellite to count. The orange arc connects the last skipped satellite to the last disconnect. Use **Pause** and **Next step** to trace the queue by hand.
4. At four remaining satellites, skip the one inside the amber ring and pick the next active one clockwise. Click **Check answer**. A correct checkpoint answer earns one point, independently of the original survivor pick. A miss earns zero.
5. Choose **Next round** after reading the halving trace. Reach three points by the end to win. **Play again** starts a fresh game, and **Restart** resets play at any time.

Use the sound button to mute or enable the short cues for lock-in, the checkpoint, and the outcome of a pick. Windows uses `winsound`, macOS uses the system audio player, and Linux uses an available WAV player (such as `paplay`, `aplay`, or `ffplay`). A machine without a supported player can play silently.

**Example:** For n = 7 and a prediction of 7, the game removes 2, 4, 6, 1, 5, and 3 in that order. Position 7 survives. The queue takes six eliminations. The halving solver makes three calls (7 → 3 → 1).

![Result for seven positions](docs/game-result.png)

## Algorithms and complexity

**Brute-force queue simulation.** A `collections.deque` starts with positions 1 through n. On each turn, remove the front position and append it, then remove the new front permanently. The next turn starts at the new front.

**Decrease-and-conquer by half.** J(1) = 1. For even n = 2k, the remaining labels after the first pass are 1, 3, …, 2k − 1. The answer for the smaller circle maps back through J(2k) = 2J(k) − 1. For odd n = 2k + 1, position 1 is removed at the wraparound and counting resumes at position 3. The mapping is J(2k + 1) = 2J(k) + 1.

| Solver | Time | Auxiliary space | Work used in the comparison |
| --- | --- | --- | --- |
| Queue | Θ(n) | Θ(n) | Exactly n − 1 eliminations, after loading n positions |
| Halving | Θ(1 + log n) | Θ(1 + log n) | Exactly ⌊log₂ n⌋ + 1 calls on the game's inputs |

Bounds use the Part I report's unit-cost model. A Θ bound gives both the corresponding O and Ω bounds. Each size determines the workload, so the best, average, and worst cases at a fixed size coincide. The singleton is a constant-time and constant-space base case. For arbitrary-size Python integers, arithmetic cost grows with bit length. The halving function uses an explicit list of pending parity decisions for inputs with 200 or more bits to avoid deep recursion. It still takes one halving step per level.

The comparison shows operation counts. A recursive call and a queue elimination do different amounts of work. Python/Tk drawing and history formatting are separate from the solver bounds. The board redraws n markers at each step, so visual playback does O(n²) marker drawing over a complete game.

## Project files

```text
josephus-puzzle-game/
├── .gitignore
├── README.md
├── josephus.py
├── main.py
├── sound.py
├── sounds/  (four original WAV cues)
├── docs/
│   ├── assignment-4-report.pdf
│   ├── game-in-progress.png
│   ├── game-result.png
│   └── viva-guide.md
└── tests/
    ├── test_gui.py
    ├── test_josephus.py
    └── test_sound.py
```

## Tests

Run `python3 -m unittest discover -s tests -v` from the project directory (use `py -3` on Windows). The GUI tests require a graphical display and are marked skipped when Tk cannot open one. The solver tests compare both algorithms against the report's example table and against a closed-form test oracle for sizes 1–2,999. They also cover invalid input and a one-million-position case.

## Limitations

The game fixes the step size at two, as in Puzzle #141. The scored rounds use up to 23 positions to keep the board readable. The solvers accept larger positive integers independently of the GUI, subject to available memory. The desktop app and its tests were verified on Linux. The sound cues were decoded and played to a virtual Linux audio device. The Windows and macOS launch steps use the standard Python/Tk workflow and were not exercised here.
