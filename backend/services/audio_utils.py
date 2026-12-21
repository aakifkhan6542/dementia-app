"""Validation of the WAV recording sent by the browser."""
import io
import wave

from backend.errors import bad_request


def inspect_wav(data: bytes):
    """Return (sample_rate, channels, duration_s) for a PCM WAV byte string, or raise ApiError."""
    if not data or len(data) < 44:
        raise bad_request("No audio received.", "empty_audio")
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise bad_request("Audio must be a WAV file (16-bit PCM).", "invalid_audio_format")
    try:
        with wave.open(io.BytesIO(data), "rb") as wf:
            channels = wf.getnchannels()
            rate = wf.getframerate()
            width = wf.getsampwidth()
            frames = wf.getnframes()
    except (wave.Error, EOFError) as exc:
        raise bad_request(f"The WAV file could not be read: {exc}", "invalid_audio")
    if width != 2:
        raise bad_request("Audio must be 16-bit PCM.", "invalid_audio_format")
    if channels < 1 or rate < 8000 or rate > 192000:
        raise bad_request("Unsupported audio format.", "invalid_audio_format")
    return rate, channels, frames / float(rate)
