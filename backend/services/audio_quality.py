"""Quality check of the voice recording (numpy only, runs in well under a second).

The voice model was trained on clean recordings. A clipped, very quiet or noisy recording can look
like a speech change to it. This does not alter the voice score. It measures the recording so the
result can say "the sound was poor, please repeat" instead of presenting a number as if it were sound.

Measured: clipping (samples at full scale), overall and speech level (dBFS), noise floor, a rough
signal-to-noise ratio (speech level minus noise floor), and seconds of speech.
Limits are rule-of-thumb values and have not been checked on real recordings from patients.
"""
import io
import wave

import numpy as np

LIMITS = {
    "clip_fair_pct": 0.3, "clip_poor_pct": 2.0,          # % of samples at full scale
    "snr_fair_db": 12.0, "snr_poor_db": 6.0,
    "level_fair_dbfs": -38.0, "level_poor_dbfs": -45.0,  # level of the louder 10 % of 25 ms frames
    "speech_fair_s": 20.0, "speech_poor_s": 10.0,
    "silent_peak": 0.005,
}
FRAME_S = 0.025
CLIP_LEVEL = 0.985

TEXT = {
    "silent": "The recording is almost silent. Check that the right microphone is on.",
    "clipping": "The sound was too loud and distorted. Sit a little further from the microphone.",
    "noisy": "There was a lot of background noise. Use a quiet room.",
    "too_quiet": "The voice was very quiet. Speak up or move closer to the microphone.",
    "too_little_speech": "There was not much speech in the recording.",
}


def _decode(wav_bytes):
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        ch, width, rate, n = wf.getnchannels(), wf.getsampwidth(), wf.getframerate(), wf.getnframes()
        raw = wf.readframes(n)
    if width != 2:
        raise ValueError("16-bit PCM expected")
    x = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    if ch > 1:
        x = x[: len(x) // ch * ch].reshape(-1, ch).mean(axis=1)
    return x, rate


def analyse_samples(x, rate):
    x = np.asarray(x, dtype=float)
    if x.size < int(rate * FRAME_S) * 4:
        return {"grade": "poor", "issues": ["too_little_speech"], "messages": [TEXT["too_little_speech"]],
                "speech_s": 0.0, "clipping_pct": 0.0, "snr_db": None, "level_dbfs": None, "noise_dbfs": None}
    x = x - np.mean(x)                                          # remove any DC offset
    peak = float(np.max(np.abs(x)))
    clip_pct = float(np.mean(np.abs(x) >= CLIP_LEVEL) * 100.0)
    n = int(rate * FRAME_S)
    frames = x[: x.size // n * n].reshape(-1, n)
    db = 20.0 * np.log10(np.maximum(np.sqrt(np.mean(frames ** 2, axis=1)), 1e-6))
    noise = float(np.percentile(db, 10))
    level = float(np.percentile(db, 90))
    snr = level - noise
    speech_mask = (db > noise + 10.0) & (db > -55.0)
    speech_s = float(np.sum(speech_mask) * FRAME_S)

    L = LIMITS
    issues, grade = [], "good"

    def worse(g):
        nonlocal grade
        if g == "poor" or grade == "good":
            grade = g

    if peak < L["silent_peak"]:
        issues.append("silent"); worse("poor")
    else:
        if clip_pct >= L["clip_poor_pct"]:
            issues.append("clipping"); worse("poor")
        elif clip_pct >= L["clip_fair_pct"]:
            issues.append("clipping"); worse("fair")
        if snr < L["snr_poor_db"]:
            issues.append("noisy"); worse("poor")
        elif snr < L["snr_fair_db"]:
            issues.append("noisy"); worse("fair")
        if level < L["level_poor_dbfs"]:
            issues.append("too_quiet"); worse("poor")
        elif level < L["level_fair_dbfs"]:
            issues.append("too_quiet"); worse("fair")
        if speech_s < L["speech_poor_s"]:
            issues.append("too_little_speech"); worse("poor")
        elif speech_s < L["speech_fair_s"]:
            issues.append("too_little_speech"); worse("fair")
    return {"grade": grade, "issues": issues, "messages": [TEXT[i] for i in issues],
            "speech_s": round(speech_s, 1), "clipping_pct": round(clip_pct, 2), "snr_db": round(snr, 1),
            "level_dbfs": round(level, 1), "noise_dbfs": round(noise, 1), "sample_rate": int(rate)}


def assess(wav_bytes):
    """Quality of a WAV recording, or None if it cannot be read (the voice analysis then decides)."""
    try:
        x, rate = _decode(wav_bytes)
        return analyse_samples(x, rate)
    except Exception:
        return None
