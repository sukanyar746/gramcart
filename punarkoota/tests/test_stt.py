"""Tests for app/stt.py with stand-in libraries: no network, no model, no credits."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

from app import stt


class FakeWhisper:
    loaded: list = []

    def __init__(self, size, **kwargs):
        self.size = size
        FakeWhisper.loaded.append(size)

    probs = [("ml", 0.6), ("kn", 0.3), ("te", 0.05), ("en", 0.05)]
    used_language = None

    def detect_language(self, audio):
        return "ml", 0.6, self.probs

    def transcribe(self, path, language=None):
        FakeWhisper.used_language = language
        return [types.SimpleNamespace(text=f" {self.size} text ")], None


class SttTest(unittest.TestCase):
    def setUp(self):
        stt._MODELS.clear()
        FakeWhisper.loaded = []
        handle, self.path = tempfile.mkstemp(suffix=".mp3")
        os.write(handle, b"OggS fake")
        os.close(handle)
        self.addCleanup(os.remove, self.path)
        self.post = mock.Mock()
        self.post.return_value.json.return_value = {"transcript": " 2 kg rice "}
        modules = mock.patch.dict(sys.modules, {
            "requests": types.SimpleNamespace(post=self.post),
            "faster_whisper": types.SimpleNamespace(WhisperModel=FakeWhisper),
            "faster_whisper.audio": types.SimpleNamespace(decode_audio=lambda p: p)})
        modules.start()
        self.addCleanup(modules.stop)

    def env(self, key):
        return mock.patch.dict(os.environ, {"SARVAM_API_KEY": key})

    def test_sarvam_used_when_key_set(self):
        with self.env("dummy"):
            self.assertEqual(stt.transcribe(self.path), "2 kg rice")
        sent = self.post.call_args.kwargs
        self.assertEqual(sent["data"]["language_code"], "unknown")
        self.assertEqual(sent["files"]["file"][2], "audio/ogg")
        self.assertEqual(FakeWhisper.loaded, [])

    def test_long_wav_is_sent_in_pieces_and_joined(self):
        import wave

        import numpy as np
        sr = 16000
        word = (6000 * np.sin(2 * np.pi * 200 * np.arange(sr) / sr)).astype(np.int16)
        pcm = np.concatenate([np.concatenate([word, np.zeros(int(0.8 * sr), dtype=np.int16)]) for _ in range(40)])
        wav = self.path + ".wav"
        with wave.open(wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm.tobytes())
        self.addCleanup(os.remove, wav)
        self.post.return_value.json.side_effect = [{"transcript": f"part{i}"} for i in range(10)]
        with self.env("dummy"):
            text = stt.transcribe(wav, "kn")
        self.assertEqual(text, "part0 part1 part2 part3")
        self.assertEqual(self.post.call_count, 4)

    def test_language_hint_is_passed(self):
        with self.env("dummy"):
            stt.transcribe(self.path, "kn")
        self.assertEqual(self.post.call_args.kwargs["data"]["language_code"], "kn-IN")

    def test_whisper_without_key(self):
        with self.env(""):
            self.assertEqual(stt.transcribe(self.path), "small text")
        self.post.assert_not_called()

    def test_whisper_auto_detect_never_picks_malayalam(self):
        with self.env(""):
            stt.transcribe(self.path)
        self.assertEqual(FakeWhisper.used_language, "kn")

    def test_whisper_hint_is_respected(self):
        with self.env(""):
            stt.transcribe(self.path, "te")
        self.assertEqual(FakeWhisper.used_language, "te")

    def test_whisper_when_sarvam_fails(self):
        self.post.side_effect = OSError("offline")
        with self.env("dummy"), self.assertLogs("app.stt", "WARNING"):
            self.assertEqual(stt.transcribe(self.path), "small text")

    def test_each_model_size_is_loaded(self):
        with self.env(""):
            stt.transcribe(self.path)
            self.assertEqual(stt.transcribe(self.path, model_size="medium"), "medium text")
            stt.transcribe(self.path)
        self.assertEqual(FakeWhisper.loaded, ["small", "medium"])


if __name__ == "__main__":
    unittest.main()
