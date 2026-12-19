"""Speech to text: Sarvam (online) first, local Whisper as the offline fallback.

Sarvam: set the SARVAM_API_KEY environment variable and `pip install requests`.
Offline fallback: `pip install faster-whisper "av<17"` (av 19 breaks faster-whisper 1.2.1).
Benchmark and limits: docs/stt_results.md. The Whisper fallback has not been measured yet.
"""
from __future__ import annotations

import logging
import os

SARVAM_URL = "https://api.sarvam.ai/speech-to-text"
SARVAM_MODEL = "saaras:v4"

ALLOWED_LANGUAGES = ("kn", "te", "hi", "ta", "en")  # Whisper auto-detect confuses Kannada with Malayalam, so choose only among these

_log = logging.getLogger(__name__)
_MODELS: dict = {}  # one loaded Whisper model per size


def _sarvam(audio_path: str, language: str | None, key: str) -> str:
    """Sarvam's quick endpoint accepts about 30 s, so long WAV recordings are cut at pauses and joined."""
    if audio_path.lower().endswith(".wav"):
        import tempfile
        import wave

        import numpy as np

        from .audio import split_at_pauses

        with wave.open(audio_path) as w:
            rate, pcm = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        if len(pcm) > 28 * rate and w.getnchannels() == 1:
            texts = []
            with tempfile.TemporaryDirectory() as tmp:
                for n, piece in enumerate(split_at_pauses(pcm, rate, 25.0)):
                    part = os.path.join(tmp, f"part{n}.wav")
                    with wave.open(part, "wb") as out:
                        out.setnchannels(1)
                        out.setsampwidth(2)
                        out.setframerate(rate)
                        out.writeframes(piece.tobytes())
                    texts.append(_sarvam_one(part, language, key))
            return " ".join(t for t in texts if t)
    return _sarvam_one(audio_path, language, key)


def _sarvam_one(audio_path: str, language: str | None, key: str) -> str:
    import requests

    with open(audio_path, "rb") as f:
        data = f.read()
    # Label the upload by content: some files named .mp3 are really Ogg
    if data[:4] == b"OggS":
        name, mime = "audio.ogg", "audio/ogg"
    else:
        name, mime = os.path.basename(audio_path), "application/octet-stream"
        if name.lower().endswith(".mp3"):
            mime = "audio/mpeg"
    response = requests.post(
        SARVAM_URL,
        headers={"api-subscription-key": key},
        data={"model": SARVAM_MODEL, "mode": "transcribe",
              "language_code": f"{language}-IN" if language else "unknown"},
        files={"file": (name, data, mime)},
        timeout=20,
    )
    response.raise_for_status()
    return (response.json().get("transcript") or "").strip()


def restricted_language(model, audio_path: str, allowed=ALLOWED_LANGUAGES) -> str | None:
    """Most likely language among `allowed` only. Returns None if detection fails."""
    try:
        from faster_whisper.audio import decode_audio

        _lang, _prob, probs = model.detect_language(decode_audio(audio_path))
        best = max((p for p in probs if p[0] in allowed), key=lambda p: p[1], default=None)
        return best[0] if best else None
    except Exception as exc:
        _log.warning("Language detection failed (%s); letting Whisper decide", type(exc).__name__)
        return None


def _whisper(audio_path: str, language: str | None, model_size: str) -> str:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError('Install faster-whisper to use offline speech to text: '
                           'pip install faster-whisper "av<17"') from exc
    if model_size not in _MODELS:
        _MODELS[model_size] = WhisperModel(model_size, compute_type="int8")
    model = _MODELS[model_size]
    if language is None:
        language = restricted_language(model, audio_path)
    segments, _info = model.transcribe(audio_path, language=language)
    return " ".join(s.text.strip() for s in segments).strip()


def transcribe(audio_path: str, language: str | None = None, model_size: str = "small") -> str:
    """language: 'kn', 'te', 'hi', 'en' or None for auto-detect. model_size applies to Whisper only."""
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    reason = "SARVAM_API_KEY is not set"
    if key:
        try:
            return _sarvam(audio_path, language, key)
        except Exception as exc:  # no network, bad key, quota, missing requests
            reason = f"Sarvam failed ({type(exc).__name__}: {str(exc)[:150]})"
            _log.warning("%s; using local Whisper", reason)
    try:
        return _whisper(audio_path, language, model_size)
    except RuntimeError as exc:
        raise RuntimeError(f"{reason}, and offline Whisper is not available: {exc}") from exc
