import json

import pytest

from tests.fakes import make_jpeg

JPEG = make_jpeg()


def new_session(client, patient=None):
    r = client.post("/api/sessions", json={"patient": patient} if patient else {})
    assert r.status_code == 201
    return r.get_json()["session_id"]


def post_frame(client, sid, kind, data=JPEG, ctype="image/jpeg"):
    return client.post(f"/api/sessions/{sid}/{kind}/frame", data=data, content_type=ctype)


# --------------------------------------------------------------------------- basics
def test_health_reports_capabilities(client):
    r = client.get("/api/health")
    body = r.get_json()
    assert r.status_code == 200 and body["status"] == "ok"
    assert set(body["capabilities"]) == {"mediapipe", "librosa", "voice_model_loaded", "asr"}


def test_every_response_has_request_id_and_security_headers(client):
    r = client.get("/api/health", headers={"X-Request-ID": "abc123"})
    assert r.headers["X-Request-ID"] == "abc123"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Cache-Control"] == "no-store"
    assert "camera=(self)" in r.headers["Permissions-Policy"]
    assert "X-Response-Time-ms" in r.headers


def test_cors_header_for_api_origin(client):
    r = client.get("/api/health", headers={"Origin": "http://example.test"})
    assert r.headers.get("Access-Control-Allow-Origin") in ("*", "http://example.test")


def test_unknown_api_route_returns_json_404(client):
    r = client.get("/api/nope")
    assert r.status_code == 404
    assert r.get_json()["error"]["code"] == "not_found"


def test_wrong_method_returns_json_405(client):
    r = client.get("/api/sessions")
    assert r.status_code == 405 and r.get_json()["error"]["code"] == "method_not_allowed"


def test_index_page_is_served(client):
    r = client.get("/")
    assert r.status_code == 200 and b"<html" in r.data.lower()


# --------------------------------------------------------------------------- sessions
def test_session_lifecycle(client):
    sid = new_session(client, {"name": "  Leela Menon ", "age": "71", "extra": "ignored"})
    got = client.get(f"/api/sessions/{sid}").get_json()
    assert got["patient"] == {"name": "Leela Menon", "age": 71}
    assert got["tests"] == {"blink": "not_started", "gaze": "not_started", "voice": "not_started"}
    assert client.delete(f"/api/sessions/{sid}").get_json() == {"deleted": True}
    r = client.get(f"/api/sessions/{sid}")
    assert r.status_code == 404 and r.get_json()["error"]["code"] == "session_not_found"


@pytest.mark.parametrize("patient", [{"age": "abc"}, {"age": 5}, {"name": "x" * 200}, {"name": 12}])
def test_invalid_patient_fields_are_rejected(client, patient):
    r = client.post("/api/sessions", json={"patient": patient})
    assert r.status_code == 400 and r.get_json()["error"]["code"] in ("invalid_field",)


def test_session_limit(app, client):
    app.extensions["crat"].sessions.max_sessions = 1
    new_session(client)
    r = client.post("/api/sessions", json={})
    assert r.status_code == 503 and r.get_json()["error"]["code"] == "too_many_sessions"


def test_unknown_session_for_every_test_route(client):
    for path in ("blink/start", "blink/stop", "gaze/start", "gaze/stop", "voice"):
        assert client.post(f"/api/sessions/deadbeef/{path}").status_code == 404
    assert client.get("/api/sessions/deadbeef/results").status_code == 404


# --------------------------------------------------------------------------- frame validation
def test_frame_before_start_is_a_conflict(client):
    sid = new_session(client)
    r = post_frame(client, sid, "blink")
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "blink_not_started"
    r = post_frame(client, sid, "gaze")
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "gaze_not_started"


@pytest.mark.parametrize("kind", ["blink", "gaze"])
def test_bad_frames_are_rejected(client, kind):
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/{kind}/start")
    assert post_frame(client, sid, kind, data=b"").get_json()["error"]["code"] == "empty_frame"
    assert post_frame(client, sid, kind, data=b"not an image").get_json()["error"]["code"] == "invalid_frame"
    assert post_frame(client, sid, kind, data=make_jpeg(40, 40)).get_json()["error"]["code"] == "invalid_frame_size"
    r = post_frame(client, sid, kind, data=b"\x00" * (3 * 1024 * 1024))
    assert r.status_code == 413 and r.get_json()["error"]["code"] == "payload_too_large"


# --------------------------------------------------------------------------- blink over HTTP
def drive_blink(client, sid, scene, clock, blink_every=3.5, seconds=62, dt=0.1):
    t0 = clock()
    last = None
    while clock() - t0 < seconds:
        t = clock() - t0
        closed = t >= 6 and ((t - 6) % blink_every) < 0.2
        scene.ear = 0.12 if closed else 0.32
        r = post_frame(client, sid, "blink")
        assert r.status_code == 200, r.get_json()
        last = r.get_json()
        clock.advance(dt)
        if last["state"]["done"]:
            break
    return last


def test_blink_test_over_http(client, scene, clock):
    sid = new_session(client)
    start = client.post(f"/api/sessions/{sid}/blink/start").get_json()
    assert start["state"]["active"] and start["state"]["total_s"] == 60.0
    last = drive_blink(client, sid, scene, clock)
    assert last["state"]["done"] and last["state"]["auto_stopped"]
    res = last["result"]
    assert res["completed"] and 12 <= res["blink_rate"] <= 25 and res["risk_level"] == "LOW"
    assert len(res["ear_series"]) <= 400
    again = client.post(f"/api/sessions/{sid}/blink/stop").get_json()
    assert again["result"]["total_blinks"] == res["total_blinks"]
    assert client.get(f"/api/sessions/{sid}/blink").get_json()["status"] == "done"
    json.dumps(res)


# --------------------------------------------------------------------------- gaze over HTTP
def drive_gaze(client, sid, scene, clock, dt=0.1, max_seconds=200, react=0.4, correct=True):
    start = client.post(f"/api/sessions/{sid}/gaze/start").get_json()["state"]
    snap, since = start, None
    t0 = clock()
    last = None
    while clock() - t0 < max_seconds:
        st = snap["state"]
        if st == "CALIBRATION":
            scene.ratio = {"LEFT": 0.25, "CENTER": 0.5, "RIGHT": 0.75}.get(snap["calibration_stage"], 0.5)
        elif st == "STIMULUS":
            since = since if since is not None else clock()
            side = snap["stimulus"] if correct else ("LEFT" if snap["stimulus"] == "RIGHT" else "RIGHT")
            scene.ratio = 0.5 if clock() - since < react else (0.2 if side == "LEFT" else 0.8)
        else:
            since, scene.ratio = None, 0.5
        r = post_frame(client, sid, "gaze")
        assert r.status_code == 200, r.get_json()
        last = r.get_json()
        snap = last["state"]
        clock.advance(dt)
        if snap["done"]:
            break
    return last


def test_gaze_test_over_http(client, scene, clock):
    sid = new_session(client)
    last = drive_gaze(client, sid, scene, clock)
    assert last["state"]["state"] == "FINISHED"
    res = last["result"]
    assert res["trials"] == 10 and res["accuracy"] == 100 and res["score_info"]["available"]
    assert client.get(f"/api/sessions/{sid}/gaze").get_json()["status"] == "done"
    json.dumps(res)


def test_restarting_a_test_replaces_the_previous_run(client, scene, clock):
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/gaze/start")
    session = client.application.extensions["crat"].sessions.get(sid)
    first = session.gaze
    client.post(f"/api/sessions/{sid}/gaze/start")
    assert session.gaze is not first and first.face_mesh.closed


def test_deleting_a_session_closes_the_trackers(client, scene):
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/gaze/start")
    client.post(f"/api/sessions/{sid}/blink/start")
    s = client.application.extensions["crat"].sessions.get(sid)
    gaze_mesh, blink_det = s.gaze.face_mesh, s.blink.detector
    client.delete(f"/api/sessions/{sid}")
    assert gaze_mesh.closed and blink_det.closed


def test_expired_sessions_are_purged(client, clock):
    store = client.application.extensions["crat"].sessions
    sid = new_session(client)
    store._sessions[sid].last_seen -= store.ttl + 5
    assert client.get(f"/api/sessions/{sid}").status_code == 404


# --------------------------------------------------------------------------- results
def test_results_with_nothing_done_are_unavailable(client):
    sid = new_session(client)
    body = client.get(f"/api/sessions/{sid}/results").get_json()
    assert body["overall"]["available"] is False
    assert body["eye"]["available"] is False and body["gaze"]["available"] is False
    assert body["voice"]["status"] == "not_started"
    assert "does not diagnose" in body["disclaimer"]


def test_results_combine_eye_and_gaze_with_renormalised_weights(client, scene, clock):
    sid = new_session(client, {"name": "Test"})
    client.post(f"/api/sessions/{sid}/blink/start")
    drive_blink(client, sid, scene, clock)
    drive_gaze(client, sid, scene, clock)
    body = client.get(f"/api/sessions/{sid}/results").get_json()
    eye, gaze, overall = body["eye"], body["gaze"], body["overall"]
    assert eye["available"] and gaze["available"] and not body["voice"]["available"]
    assert overall["used"] == ["eye", "gaze"]
    # weights 0.35 / 0.25 renormalised over the two present tests
    assert overall["weights"] == {"eye": 0.583, "gaze": 0.417}
    expected = round(eye["score"] * 0.35 / 0.60 + gaze["score"] * 0.25 / 0.60, 1)
    assert abs(overall["score"] - expected) <= 0.11
    # the contributions add back up to the overall score
    total = sum(c["contribution"] for c in body["explanation"]["contributions"])
    assert abs(total - overall["score"]) <= 0.5
    assert body["patient"] == {"name": "Test"}
