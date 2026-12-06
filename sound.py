"""Play the game's short WAV cues without blocking Tk's event loop."""
from pathlib import Path
import shutil
import subprocess
import sys

if sys.platform == "win32":
    import winsound


class Sound:
    def __init__(self):
        self.process = None
        self.player = next((path for name in ("afplay", "paplay", "aplay", "ffplay")
                            if (path := shutil.which(name))), None)
        self.available = sys.platform == "win32" or self.player is not None
        self.enabled = self.available

    def stop(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
            self.process.wait()
            self.process = None
        if sys.platform == "win32":
            winsound.PlaySound(None, 0)

    def play(self, cue):
        if not self.enabled:
            return
        self.stop()
        path = Path(__file__).parent / "sounds" / f"{cue}.wav"
        try:
            if sys.platform == "win32":
                winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
            else:
                flags = ["-nodisp", "-autoexit", "-loglevel", "quiet"] if Path(self.player).name == "ffplay" else []
                self.process = subprocess.Popen([self.player, *flags, str(path)],
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, RuntimeError):
            self.enabled = False
