"""Blinks measured quietly during the voice task (context "voice"), with a warm-up that is not counted."""
import json

from tests.fakes import make_wav
from tests.test_api import JPEG, new_session, post_frame


def drive(client, sid, scene, clock, pattern, seconds, dt=0.1, stop_at_done=True):
    """pattern(t) -> True while the eyes are closed."""
    t0, last = clock(), None
    while clock() - t0 < seconds:
        t = clock() - t0
        scene.ear = 0.12 if pattern(t) else 0.32
        r = post_frame(client, sid, "blink")
        assert r.status_code == 200, r.get_json()
        last = r.get_json()
        clock.advance(dt)
        if stop_at_done and last["state"]["done"]:
            break
    return last


def start_voice(client, sid):
    return client.post(f"/api/sessions/{sid}/blink/start", json={"context": "voice"})


def test_context_is_validated_and_defaults_to_standalone(client):
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/blink/start", json={"context": "nope"})
    assert r.status_code == 400 and r.get_json()["error"]["code"] == "invalid_field"
    s = client.post(f"/api/sessions/{sid}/blink/start").get_json()["state"]       # no body: as before
    assert s["context"] == "standalone" and s["total_s"] == 60.0 and s["warming_up"] is False
    s = client.post(f"/api/sessions/{sid}/blink/start", data="not json", content_type="text/plain").get_json()["state"]
    assert s["context"] == "standalone"


def test_voice_context_settings(client):
    sid = new_session(client)
    s = start_voice(client, sid).get_json()["state"]
    assert s["context"] == "voice" and s["total_s"] == 80.0 and s["warming_up"] is True


def test_standalone_run_counts_every_second_as_before(client, scene, clock):
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/blink/start")
    res = drive(client, sid, scene, clock, lambda t: t >= 6 and ((t - 6) % 3.5) < 0.2, 62)["result"]
    assert res["warmup_frames"] == 0 and res["warmup_s"] == 0.0 and res["context"] == "standalone"


def test_voice_run_over_a_58_second_task(client, scene, clock):
    """3 s countdown + 55 s of talking = 58 s of frames; this is what the browser sends."""
    sid = new_session(client)
    start_voice(client, sid)
    drive(client, sid, scene, clock, lambda t: t >= 12 and ((t - 12) % 3.5) < 0.2, 58)
    res = client.post(f"/api/sessions/{sid}/blink/stop").get_json()["result"]
    assert res["completed"], res
    assert res["context"] == "voice" and res["warmup_s"] == 5.0
    assert 40 <= res["warmup_frames"] <= 51                      # about 5 s at 10 frames a second
    assert res["measurement_window_s"] >= 44                      # the analyser's own minimum
    assert 12 <= res["blink_rate"] <= 25
    json.dumps(res)


def test_blinks_in_the_warm_up_are_not_counted(client, scene, clock):
    sid = new_session(client)
    start_voice(client, sid)
    # A blink every 0.6 s for the first 5 s (nervous start), then calm blinking afterwards.
    pattern = lambda t: (t < 5 and (t % 0.6) < 0.2) or (t >= 12 and ((t - 12) % 3.5) < 0.2)
    drive(client, sid, scene, clock, pattern, 58)
    res = client.post(f"/api/sessions/{sid}/blink/stop").get_json()["result"]
    assert res["completed"] and res["blink_rate"] < 25, res["blink_rate"]
    assert res["total_blinks"] == 14                              # only the calm blinks after t = 12 s; the 9 in the first 5 s are ignored


def test_voice_run_does_not_stop_itself_at_60_seconds(client, scene, clock):
    sid = new_session(client)
    start_voice(client, sid)
    last = drive(client, sid, scene, clock, lambda t: False, 70, stop_at_done=False)
    assert last["state"]["active"] and not last["state"]["done"]
    last = drive(client, sid, scene, clock, lambda t: False, 15, stop_at_done=False)
    assert last["state"]["done"] and last["state"]["auto_stopped"]   # safety cap at 80 s


def test_too_short_voice_run_is_not_scored(client, scene, clock):
    sid = new_session(client)
    start_voice(client, sid)
    drive(client, sid, scene, clock, lambda t: False, 40)
    res = client.post(f"/api/sessions/{sid}/blink/stop").get_json()["result"]
    assert res["completed"] is False and res["risk_score"] is None


def test_results_label_where_blinks_were_measured(client, scene, clock):
    sid = new_session(client)
    start_voice(client, sid)
    drive(client, sid, scene, clock, lambda t: t >= 12 and ((t - 12) % 3.5) < 0.2, 58)
    client.post(f"/api/sessions/{sid}/blink/stop")
    eye = client.get(f"/api/sessions/{sid}/results").get_json()["eye"]
    assert eye["available"] and eye["context"] == "voice" and eye["warmup_s"] == 5.0


def test_consent_flag_is_kept_in_the_profile(client):
    sid = client.post("/api/sessions", json={"patient": {"name": "A", "consent": True}}).get_json()["session_id"]
    assert client.get(f"/api/sessions/{sid}").get_json()["patient"]["consent"] is True
