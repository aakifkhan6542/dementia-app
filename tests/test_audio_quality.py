import io
import wave

import numpy as np

from backend.services import audio_quality as aq
from backend.services import certainty
from tests.fakes import make_wav

SR = 16000


def tone(seconds, amp, noise=0.0, seed=0, bursts=True):
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * SR)) / SR
    x = amp * np.sin(2 * np.pi * 150 * t) * (1 + 0.5 * np.sin(2 * np.pi * 3 * t))
    if bursts:
        x = x * ((np.sin(2 * np.pi * 0.4 * t) > -0.5).astype(float))
    return x + rng.normal(0, noise, len(t)) if noise else x


def wav_bytes(x, rate=SR):
    pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(rate)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def test_clean_recording_is_good():
    q = aq.assess(wav_bytes(tone(50, 0.3, noise=0.002)))
    assert q["grade"] == "good" and q["issues"] == []
    assert q["snr_db"] > 25 and q["speech_s"] > 25


def test_clipped_recording_is_poor():
    q = aq.assess(wav_bytes(tone(50, 3.0, noise=0.002)))       # driven far past full scale
    assert q["grade"] == "poor" and "clipping" in q["issues"] and q["clipping_pct"] > 2


def test_very_noisy_recording_is_not_good():
    q = aq.assess(wav_bytes(tone(50, 0.05, noise=0.04)))
    assert q["grade"] in ("fair", "poor") and "noisy" in q["issues"]


def test_quiet_recording_is_poor():
    q = aq.assess(wav_bytes(tone(50, 0.004, noise=0.00005)))
    assert q["grade"] == "poor" and ("too_quiet" in q["issues"] or "silent" in q["issues"])


def test_silent_recording_is_poor():
    q = aq.assess(wav_bytes(np.zeros(SR * 30)))
    assert q["grade"] == "poor" and q["issues"] == ["silent"]


def test_too_little_speech_is_flagged():
    x = np.zeros(SR * 50)
    x[:SR * 4] = tone(4, 0.3, bursts=False)
    q = aq.assess(wav_bytes(x + np.random.default_rng(1).normal(0, 0.001, len(x))))
    assert "too_little_speech" in q["issues"] and q["grade"] == "poor"


def test_unreadable_audio_returns_none_instead_of_raising():
    assert aq.assess(b"not a wav") is None
    assert aq.assess(b"") is None


def test_stereo_is_mixed_down():
    mono = tone(40, 0.3, noise=0.002)
    pcm = (np.stack([mono, mono], axis=1) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    assert aq.assess(buf.getvalue())["grade"] == "good"


def test_certainty_voice_audio_reasons():
    overall = {"available": True, "score": 30.0, "used": ["voice", "eye"]}
    scores = {"voice": 30.0, "eye": 28.0}
    poor = certainty.assess(overall, scores, qualities={"voice": "poor"})
    assert poor["level"] == "unclear" and any(r["code"] == "voice_audio_poor" for r in poor["reasons"])
    fair = certainty.assess(overall, scores, qualities={"voice": "fair"})
    assert fair["level"] == "limited" and any(r["code"] == "voice_audio_fair" for r in fair["reasons"])
    good = certainty.assess(overall, scores, qualities={"voice": "good"})
    assert not any(r["code"].startswith("voice_audio") for r in good["reasons"])


def test_voice_upload_stores_audio_quality(client):
    from tests.test_voice_api import new_session, wait_for
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/voice", data=make_wav(20), content_type="audio/wav")
    assert r.status_code == 202
    assert wait_for(client, sid)["status"] == "done"
    q = client.get(f"/api/sessions/{sid}/results").get_json()["voice"]["audio_quality"]
    assert q and q["grade"] in ("good", "fair", "poor") and "snr_db" in q


def test_failed_model_load_does_not_leave_the_session_stuck(app, client):
    from tests.test_voice_api import new_session
    svc = app.extensions["crat"].voice
    original = svc._analyser
    svc._analyser = None

    def broken():
        raise RuntimeError("librosa missing")
    svc._factory = broken
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/voice", data=make_wav(20), content_type="audio/wav")
    assert r.status_code >= 500
    assert client.get(f"/api/sessions/{sid}/voice").get_json()["status"] == "not_started"
    svc._factory = lambda: original                       # fixed: a retry is accepted, not "voice_busy"
    r2 = client.post(f"/api/sessions/{sid}/voice", data=make_wav(20), content_type="audio/wav")
    assert r2.status_code == 202
