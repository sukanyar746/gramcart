"""Microphone recording that stops by itself when you finish speaking.

Why this exists: many laptop microphones do not support 16 kHz, and starting and stopping by
pressing Enter clips the first word or records a long silence. Here we record at the microphone's
own sample rate, wait for speech, keep half a second before it, stop 4 s after you stop talking (or when you press Enter),
make the volume even, and convert to the 16 kHz mono WAV that speech-to-text likes.
"""
from __future__ import annotations

import queue
import wave
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np

TARGET_RATE = 16000
BLOCK_SECONDS = 0.05


@dataclass
class Recording:
    path: Path
    seconds: float
    peak: float  # loudest point before volume was evened out, 0 to 1
    warning: str = ""


class Endpointer:
    """Feed it blocks of audio; it tells you when speech started and when it ended."""

    def __init__(self, silence_seconds=4.0, start_timeout=10.0, max_seconds=90.0, pre_roll=0.5, calibrate_blocks=6):
        n = lambda s: max(1, round(s / BLOCK_SECONDS))
        self.silence_blocks, self.timeout_blocks, self.max_blocks = n(silence_seconds), n(start_timeout), n(max_seconds)
        self.pre = deque(maxlen=n(pre_roll))
        self.calibrate_blocks, self.noise, self.threshold = calibrate_blocks, [], 0.01
        self.blocks: list[np.ndarray] = []
        self.started, self.loud_run, self.quiet_run, self.total = False, 0, 0, 0
        self.state = "waiting"

    @staticmethod
    def level(block) -> float:
        return float(np.sqrt(np.mean(np.square(block)))) if len(block) else 0.0

    def push(self, block: np.ndarray) -> str:
        if self.state in ("done", "timeout"):
            return self.state
        self.total += 1
        rms = self.level(block)
        if len(self.noise) < self.calibrate_blocks:  # first 0.3 s: measure room noise (the quietest block counts)
            self.noise.append(rms)
            if len(self.noise) == self.calibrate_blocks:
                self.threshold = max(0.01, min(min(self.noise), 0.02) * 3.0)
        loud = rms > self.threshold and len(self.noise) >= self.calibrate_blocks
        if not self.started:
            self.pre.append(block)
            self.loud_run = self.loud_run + 1 if loud else 0
            if self.loud_run >= 2:
                self.started, self.state = True, "speech"
                self.blocks = list(self.pre)
            elif self.total >= self.timeout_blocks:
                self.state = "timeout"
        else:
            self.blocks.append(block)
            self.quiet_run = 0 if loud else self.quiet_run + 1
            if self.quiet_run >= self.silence_blocks or self.total >= self.max_blocks:
                self.state = "done"
        return self.state

    def audio(self) -> np.ndarray:
        if not self.blocks:
            return np.zeros(0, dtype=np.float32)
        keep = len(self.blocks) - max(0, self.quiet_run - round(0.3 / BLOCK_SECONDS))  # keep 0.3 s of tail
        return np.concatenate(self.blocks[:max(1, keep)])


def to_16k(samples: np.ndarray, rate: int) -> np.ndarray:
    if rate == TARGET_RATE or len(samples) == 0:
        return samples
    if rate % TARGET_RATE == 0:
        f = rate // TARGET_RATE
        return samples[: len(samples) // f * f].reshape(-1, f).mean(axis=1)
    width = max(1, round(rate / TARGET_RATE))  # smooth first so high sounds do not fold back
    smooth = np.convolve(samples, np.ones(width) / width, mode="same")
    n = int(len(samples) * TARGET_RATE / rate)
    return np.interp(np.linspace(0, len(samples) - 1, n), np.arange(len(samples)), smooth)


def prepare(samples: np.ndarray, rate: int) -> tuple[np.ndarray, float]:
    """Mono float audio -> (16 kHz int16 samples with even volume, original peak)."""
    x = to_16k(samples.astype(np.float64) - (samples.mean() if len(samples) else 0), rate)
    peak = float(np.abs(x).max()) if len(x) else 0.0
    if 0.003 < peak < 0.7:
        x = x * min(0.8 / peak, 30.0)
    return (np.clip(x, -1, 1) * 32767).astype(np.int16), peak


def save_wav(path: Path, pcm: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TARGET_RATE)
        w.writeframes(pcm.tobytes())


def enter_pressed() -> bool:
    """True if the user pressed Enter since the last check (lets them end a long order at once)."""
    try:
        import msvcrt  # Windows
        hit = False
        while msvcrt.kbhit():
            hit = msvcrt.getwch() in ("\r", "\n") or hit
        return hit
    except ImportError:
        pass
    try:
        import select
        import sys
        if select.select([sys.stdin], [], [], 0)[0]:
            sys.stdin.readline()
            return True
    except Exception:
        pass
    return False


def split_at_pauses(pcm: np.ndarray, rate: int = TARGET_RATE, max_seconds: float = 25.0) -> list[np.ndarray]:
    """Cut long audio into pieces of at most max_seconds, always at the quietest moment (between words)."""
    limit = int(max_seconds * rate)
    win = int(0.3 * rate)
    pieces, rest = [], pcm
    while len(rest) > limit:
        lo = max(win, limit - int(8 * rate))  # look for a pause in the last 8 seconds of the allowed length
        x = np.abs(rest[lo:limit].astype(np.float64))
        energy = np.convolve(x, np.ones(win) / win, mode="valid")
        cut = lo + int(np.argmin(energy)) + win // 2
        pieces.append(rest[:cut])
        rest = rest[cut:]
    return pieces + [rest]


def input_devices() -> list[tuple[int, str, int, bool]]:
    import sounddevice as sd
    default = sd.default.device[0] if hasattr(sd.default.device, "__getitem__") else sd.default.device
    hosts = sd.query_hostapis()
    return [(i, f"{d['name']} [{hosts[d['hostapi']]['name']}]", int(d["default_samplerate"]), i == default)
            for i, d in enumerate(sd.query_devices()) if d["max_input_channels"] > 0]


def record(path: Path, device: int | None = None, silence_seconds=4.0, max_seconds=90.0, fixed_seconds=None,
           show=print) -> Recording | None:
    """Record one utterance. Returns None if nothing was heard. fixed_seconds records exactly that long."""
    import sounddevice as sd

    info = sd.query_devices(device, "input")
    rate = int(info["default_samplerate"])
    ep = Endpointer(silence_seconds=silence_seconds, max_seconds=max_seconds)
    q: queue.Queue = queue.Queue()
    everything: list[np.ndarray] = []
    show(f"Microphone: {info['name']} ({rate} Hz)")
    show("Listening... say your whole order, with as many items as you like. Pauses are fine. "
         "Press Enter when you finish, or just stay quiet for 4 seconds." if not fixed_seconds
         else f"Recording {fixed_seconds} seconds... speak now.")
    with sd.InputStream(device=device, channels=1, samplerate=rate, dtype="float32",
                        blocksize=int(rate * BLOCK_SECONDS), callback=lambda d, *_: q.put(d[:, 0].copy())):
        while True:
            try:
                block = q.get(timeout=3)
            except queue.Empty:
                raise RuntimeError("the microphone gave no sound data; try another one with --mic")
            everything.append(block)
            lvl = min(10, int(Endpointer.level(block) * 120))
            print("\r  level [" + "#" * lvl + "-" * (10 - lvl) + "]", end="", flush=True)
            if fixed_seconds:
                if len(everything) * BLOCK_SECONDS >= fixed_seconds:
                    break
            elif ep.push(block) in ("done", "timeout"):
                break
            elif ep.started and enter_pressed():
                break
    print()
    samples = np.concatenate(everything) if fixed_seconds else ep.audio()
    if not fixed_seconds and (ep.state == "timeout" or not ep.started):
        return None
    pcm, peak = prepare(samples, rate)
    save_wav(path, pcm)
    warning = ""
    if len(pcm) / TARGET_RATE < 0.5:
        warning = "That was very short. Please say the whole order."
    elif peak < 0.01:
        warning = "Very quiet. Move closer or choose another microphone with --mic."
    return Recording(path, len(pcm) / TARGET_RATE, peak, warning)
