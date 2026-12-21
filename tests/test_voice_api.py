import time

import pytest

from tests.conftest import LIBROSA_IS_STUB
from tests.fakes import make_wav


def new_session(client):
    return client.post("/api/sessions", json={}).get_json()["session_id"]


def wait_for(client, sid, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        body = client.get(f"/api/sessions/{sid}/voice").get_json()
        if body["status"] in ("done", "error"):
            return body
        time.sleep(0.3)
    raise AssertionError("voice analysis did not finish")


def test_voice_validation_errors(client):
    sid = new_session(client)
    post = lambda data: client.post(f"/api/sessions/{sid}/voice", data=data, content_type="audio/wav")
    assert post(b"").get_json()["error"]["code"] == "empty_audio"
    assert post(b"x" * 100).get_json()["error"]["code"] == "invalid_audio_format"
    assert post(make_wav(3)).get_json()["error"]["code"] == "audio_too_short"
    assert client.get(f"/api/sessions/{sid}/voice").get_json()["status"] == "not_started"


def test_voice_too_large_is_413(client):
    sid = new_session(client)
    client.application.extensions["crat"].config.MAX_AUDIO_BYTES = 1000
    r = client.post(f"/api/sessions/{sid}/voice", data=make_wav(12), content_type="audio/wav")
    assert r.status_code == 413


def test_voice_end_to_end_with_real_model(client):
    """Real scaler + Random Forest + real run_analysis_for_gui. Features come from librosa
    (real if installed, otherwise the numpy stub in tests/fakes.py, which only proves the plumbing)."""
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/voice", data=make_wav(20), content_type="audio/wav")
    assert r.status_code == 202 and r.get_json()["status"] == "processing"
    body = wait_for(client, sid)
    assert body["status"] == "done", body
    res = body["result"]
    assert 0 <= res["risk_pct"] <= 100
    assert res["risk_category"] in ("LOW", "MILD", "MODERATE", "HIGH", "VERY HIGH")
    assert abs(sum(res["proba"]) - 1) < 1e-3
    assert set(res["metrics"]) >= {"jitter", "shimmer", "HNR", "frac_silence", "speech_rate", "pitch_variability"}
    assert res["feature_contributions"]
    assert not res["plot_paths"]

    results = client.get(f"/api/sessions/{sid}/results").get_json()
    assert results["voice"]["available"] and results["overall"]["used"] == ["voice"]
    assert results["overall"]["score"] == pytest.approx(res["risk_pct"], abs=0.11)

    # a second upload is allowed once the first finished
    r2 = client.post(f"/api/sessions/{sid}/voice", data=make_wav(12, seed=5), content_type="audio/wav")
    assert r2.status_code == 202
    assert wait_for(client, sid)["status"] == "done"


def test_voice_does_not_leave_temp_files_or_excel_logs(client, tmp_path):
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/voice", data=make_wav(12), content_type="audio/wav")
    wait_for(client, sid)
    leftovers = list((tmp_path / "tmp").glob("*.wav")) if (tmp_path / "tmp").exists() else []
    assert leftovers == []
    assert not list(tmp_path.glob("*.xlsx"))
