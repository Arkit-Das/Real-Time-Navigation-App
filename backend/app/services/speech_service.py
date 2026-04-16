from __future__ import annotations

import io
from pathlib import Path

try:
    import speech_recognition as sr
except ImportError:
    sr = None  # type: ignore[assignment]


class SpeechService:
    def __init__(self) -> None:
        self._recognizer = sr.Recognizer() if sr is not None else None

    async def speech_to_text(self, audio_bytes: bytes, filename: str) -> str:
        if sr is None or self._recognizer is None:
            raise ValueError(
                "SpeechRecognition dependency is not installed in backend environment"
            )

        extension = Path(filename or "audio.wav").suffix.lower()
        if extension not in {".wav", ".aiff", ".aif", ".flac"}:
            raise ValueError("Unsupported audio format. Use .wav, .aiff, or .flac")

        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            audio = self._recognizer.record(source)

        try:
            return self._recognizer.recognize_google(audio)
        except sr.UnknownValueError as exc:
            raise ValueError("Speech-to-text could not understand the audio") from exc
        except sr.RequestError as exc:
            raise ValueError(f"Speech recognition service failed: {exc}") from exc
