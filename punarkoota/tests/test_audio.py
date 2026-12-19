import unittest

import numpy as np

from app.audio import BLOCK_SECONDS, Endpointer, prepare, split_at_pauses, to_16k

RATE = 48000
N = int(RATE * BLOCK_SECONDS)
rng = np.random.default_rng(1)


def stream(parts):
    """parts: list of (seconds, amplitude). Speech is a 220 Hz tone plus noise; quiet is room noise."""
    t0, out = 0, []
    for seconds, amp in parts:
        n = int(seconds * RATE)
        t = (np.arange(n) + t0) / RATE
        out.append(amp * np.sin(2 * np.pi * 220 * t) + rng.normal(0, 0.003, n))
        t0 += n
    x = np.concatenate(out).astype(np.float32)
    return [x[i:i + N] for i in range(0, len(x) - N + 1, N)]


def run(blocks, **kw):
    ep = Endpointer(**kw)
    for b in blocks:
        if ep.push(b) in ("done", "timeout"):
            break
    return ep


class EndpointerTest(unittest.TestCase):
    def test_captures_speech_and_stops_after_silence(self):
        ep = run(stream([(1.0, 0), (2.0, 0.2), (7.0, 0)]))
        self.assertEqual(ep.state, "done")
        self.assertGreater(len(ep.audio()) / RATE, 2.2)   # whole sentence plus lead-in
        self.assertLess(len(ep.audio()) / RATE, 3.5)      # but not the long silence

    def test_first_word_not_cut_off(self):
        ep = run(stream([(0.4, 0), (1.5, 0.2), (6.0, 0)]))   # speaker starts right away
        self.assertEqual(ep.state, "done")
        self.assertGreater(len(ep.audio()) / RATE, 1.6)

    def test_thinking_pauses_between_items_do_not_stop(self):
        parts = [(0.5, 0), (1.5, 0.2), (3.5, 0), (1.5, 0.2), (3.5, 0), (1.5, 0.2), (6.0, 0)]
        ep = run(stream(parts))
        self.assertEqual(ep.state, "done")
        self.assertGreater(len(ep.audio()) / RATE, 11.5)   # all three items and the pauses between them

    def test_old_short_setting_would_have_cut_the_order(self):
        ep = run(stream([(0.5, 0), (1.5, 0.2), (2.0, 0), (1.5, 0.2), (3.0, 0)]), silence_seconds=1.2)
        self.assertLess(len(ep.audio()) / RATE, 3.0)      # stopped after the first item

    def test_long_order_up_to_a_minute(self):
        parts = [(0.5, 0)] + [(2.0, 0.2), (1.5, 0)] * 15 + [(6.0, 0)]
        ep = run(stream(parts))
        self.assertEqual(ep.state, "done")
        self.assertGreater(len(ep.audio()) / RATE, 50)

    def test_silence_times_out(self):
        ep = run(stream([(12.0, 0)]))
        self.assertEqual(ep.state, "timeout")

    def test_noisy_room_is_not_mistaken_for_speech(self):
        ep = run(stream([(12.0, 0.004)]))
        self.assertEqual(ep.state, "timeout")

    def test_max_length(self):
        ep = run(stream([(0.5, 0), (30.0, 0.2)]), max_seconds=5.0)
        self.assertEqual(ep.state, "done")


class SplitTest(unittest.TestCase):
    def test_long_audio_is_cut_in_pauses_under_the_limit(self):
        sr = 16000
        t = np.arange(sr) / sr
        word = (8000 * np.sin(2 * np.pi * 200 * t)).astype(np.int16)
        gap = np.zeros(int(0.8 * sr), dtype=np.int16)
        pcm = np.concatenate([np.concatenate([word, gap]) for _ in range(40)])   # about 72 s
        pieces = split_at_pauses(pcm, sr, 25.0)
        self.assertEqual(sum(len(p) for p in pieces), len(pcm))
        self.assertGreaterEqual(len(pieces), 3)
        for p in pieces[:-1]:
            self.assertLessEqual(len(p) / sr, 25.0)
            self.assertLess(np.abs(p[-int(0.1 * sr):]).max(), 500)   # cut inside a silent gap, not through a word

    def test_short_audio_is_untouched(self):
        pcm = np.ones(16000 * 10, dtype=np.int16)
        self.assertEqual(len(split_at_pauses(pcm, 16000)), 1)


class PrepareTest(unittest.TestCase):
    def test_resample_and_volume(self):
        x = (0.05 * np.sin(2 * np.pi * 300 * np.arange(RATE) / RATE)).astype(np.float32)
        pcm, peak = prepare(x, RATE)
        self.assertEqual(pcm.dtype, np.int16)
        self.assertAlmostEqual(len(pcm) / 16000, 1.0, places=2)
        self.assertAlmostEqual(peak, 0.05, places=2)
        self.assertGreater(np.abs(pcm).max(), 0.7 * 32767)  # quiet speech made louder

    def test_44100_rate(self):
        y = to_16k(np.zeros(44100), 44100)
        self.assertAlmostEqual(len(y) / 16000, 1.0, places=2)

    def test_silence_is_not_amplified_into_noise(self):
        pcm, _ = prepare(np.zeros(RATE, dtype=np.float32), RATE)
        self.assertEqual(int(np.abs(pcm).max()), 0)


if __name__ == "__main__":
    unittest.main()
