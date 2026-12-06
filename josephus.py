"""One-based Josephus solvers for the fixed step size of two."""

from collections import deque
from dataclasses import dataclass


def validate_size(n: int) -> None:
    """Check the input shared by both solvers."""
    if type(n) is not int or n < 1:
        raise ValueError("Circle size must be a positive integer.")


@dataclass(frozen=True)
class Elimination:
    skipped: int
    removed: int


class Circle:
    """Queue whose front is the next position to count."""

    def __init__(self, n: int):
        validate_size(n)
        self._queue = deque(range(1, n + 1))

    @property
    def front(self) -> int:
        """Original label at which the next count begins."""
        return self._queue[0]

    @property
    def remaining(self) -> int:
        return len(self._queue)

    @property
    def survivor(self) -> int | None:
        return self._queue[0] if self.remaining == 1 else None

    def step(self) -> Elimination | None:
        """Skip the front, remove the following position, and report the move."""
        if self.remaining == 1:
            return None
        skipped = self._queue.popleft()
        self._queue.append(skipped)
        return Elimination(skipped, self._queue.popleft())


def simulate(n: int) -> int:
    """Find the survivor by carrying out every elimination."""
    circle = Circle(n)
    while circle.remaining > 1:
        circle.step()
    survivor = circle.survivor
    assert survivor is not None
    return survivor


def halving(n: int, *, trace: list[int] | None = None) -> int:
    """Find the survivor using the report's decrease-by-half recurrence."""
    validate_size(n)
    # Near Python's stack limit, keep the same recurrence with explicit frames.
    if n.bit_length() >= 200:
        frames = []
        while n > 1:
            if trace is not None:
                trace.append(n)
            frames.append(n % 2)
            n //= 2
        if trace is not None:
            trace.append(1)
        answer = 1
        for parity in reversed(frames):
            answer = 2 * answer + (1 if parity else -1)
        return answer
    return _halve(n, trace)


def _halve(n: int, trace: list[int] | None) -> int:
    if trace is not None:
        trace.append(n)
    if n == 1:
        return 1
    smaller = _halve(n // 2, trace)
    return 2 * smaller + (1 if n % 2 else -1)
