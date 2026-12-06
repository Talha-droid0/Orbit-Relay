import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from sound import Sound


class SoundTests(unittest.TestCase):
    def test_cues_have_audio_data(self):
        for cue in ("lock", "checkpoint", "correct", "miss"):
            with wave.open(str(Path(__file__).resolve().parents[1] / "sounds" / f"{cue}.wav")) as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertGreater(wav.getnframes(), 2000)
                self.assertGreater(len(set(wav.readframes(2000))), 1)

    def test_muting_suppresses_playback(self):
        sound = Sound()
        sound.enabled = False
        with patch.object(sound, "stop") as stop:
            sound.play("lock")
            stop.assert_not_called()
