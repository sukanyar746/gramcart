"""Text to speech with Sarvam (bulbul). Needs SARVAM_API_KEY and `pip install requests`.

synthesize() returns audio bytes. For a WhatsApp voice reply use codec="mp3" (WhatsApp accepts audio/mpeg).
"""
from __future__ import annotations

import base64
import os

TTS_URL = "https://api.sarvam.ai/text-to-speech"
LANG_CODES = {"kn": "kn-IN", "te": "te-IN", "hi": "hi-IN", "ta": "ta-IN", "en": "en-IN"}


def synthesize(text: str, lang: str = "en", codec: str = "wav") -> bytes:
    import requests

    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if not key:
        raise RuntimeError("SARVAM_API_KEY is not set")
    response = requests.post(
        TTS_URL, headers={"api-subscription-key": key},
        json={"text": text[:2500], "language_code": LANG_CODES.get(lang, "en-IN"), "model": "bulbul:v3",
              "speaker": "shubh", "output_audio_codec": codec},
        timeout=30)
    response.raise_for_status()
    audios = response.json().get("audios") or []
    if not audios:
        raise RuntimeError("Sarvam returned no audio")
    return base64.b64decode(audios[0])


def play(wav: bytes) -> None:
    """Play WAV bytes on this computer (Windows built in; elsewhere needs sounddevice)."""
    try:
        import winsound
        winsound.PlaySound(wav, winsound.SND_MEMORY)
        return
    except ImportError:
        pass
    import io
    import wave

    import numpy as np
    import sounddevice as sd

    with wave.open(io.BytesIO(wav)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        sd.play(data, w.getframerate())
        sd.wait()


def speak(text: str, lang: str = "en") -> bool:
    """Say `text` aloud. Returns False (and stays silent) if speech is not available."""
    try:
        play(synthesize(text, lang))
        return True
    except Exception as exc:
        print(f"(voice reply not available: {type(exc).__name__})")
        return False
