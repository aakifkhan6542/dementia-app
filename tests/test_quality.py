import cv2
import numpy as np
import pytest

from backend.services.quality import QualityTracker, frame_stats, frame_issues
from tests.fakes import FakeClock, make_jpeg
from tests.test_api import drive_blink, drive_gaze, new_session, post_frame


def noise(w=640, h=480, seed=0):
    rng = np.random.default_rng(seed)
    return (rng.random((h, w, 3)) * 255).astype(np.uint8)


def eyes_getter(i):
    """Landmark positions for two eyes: image-left eye around (230, 300), image-right around (370, 300)."""
    base = {33: (200, 300), 133: (260, 300), 159: (230, 290), 145: (230, 310), 160: (215, 292), 144: (215, 308),
            158: (245, 292), 153: (245, 308), 362: (340, 300), 263: (400, 300), 386: (370, 290), 374: (370, 310),
            385: (355, 292), 380: (355, 308), 387: (385, 292), 373: (385, 308)}
    return base[i]


def jpeg(img):
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return buf.tobytes()


# --------------------------------------------------------------------------- frame_stats
def test_normal_picture_has_no_issues():
    s = frame_stats(noise(), eyes_getter)
    assert not (s["dark"] or s["bright"] or s["glare"] or s["blurry"])
    assert frame_issues(s, True) == []


def test_dark_bright_and_blurry_pictures_are_flagged():
    assert frame_stats(np.full((480, 640, 3), 20, np.uint8))["dark"]
    assert frame_stats(np.full((480, 640, 3), 245, np.uint8))["bright"]
    assert frame_stats(np.full((480, 640, 3), 128, np.uint8))["blurry"]      # flat picture has no detail


def test_glare_is_only_measured_on_the_eyes():
    img = noise()
    img[285:315, 190:270] = 255                                  # white reflection on one lens
    img[285:315, 330:410] = 255
    s = frame_stats(img, eyes_getter)
    assert s["glare"] and s["glare_pct"] > 20
    elsewhere = noise()
    elsewhere[0:100, 0:200] = 255                                # bright patch far from the eyes
    s2 = frame_stats(elsewhere, eyes_getter)
    assert not s2["glare"] and s2["glare_pct"] < 3


def test_glare_is_unknown_without_landmarks():
    assert frame_stats(noise())["glare_pct"] is None


# --------------------------------------------------------------------------- tracker
def feed(tracker, clock, n, stats, face=True, dt=0.1):
    for _ in range(n):
        tracker.add(stats, face, clock())
        clock.advance(dt)


GOOD = {"glare_pct": 0.0, "glare": False, "dark": False, "bright": False, "blurry": False}


def test_tracker_grades():
    clock = FakeClock()
    t = QualityTracker(clock)
    feed(t, clock, 100, GOOD)
    s = t.summary()
    assert s["grade"] == "good" and s["issues"] == [] and abs(s["fps"] - 10.0) < 0.2

    t = QualityTracker(clock)
    feed(t, clock, 100, dict(GOOD, glare=True, glare_pct=9.0))
    assert t.summary()["grade"] == "poor" and "glare" in t.summary()["issues"]

    t = QualityTracker(clock)
    feed(t, clock, 70, GOOD); feed(t, clock, 30, GOOD, face=False)
    assert t.summary()["grade"] == "fair" and "no_face" in t.summary()["issues"]

    t = QualityTracker(clock)
    feed(t, clock, 100, dict(GOOD, dark=True))
    assert t.summary()["grade"] == "poor" and "dark" in t.summary()["issues"]

    t = QualityTracker(clock)
    feed(t, clock, 100, GOOD, dt=0.4)                            # 2.5 frames per second
    assert t.summary()["grade"] == "poor" and "low_fps" in t.summary()["issues"]

    assert QualityTracker(clock).summary()["grade"] == "poor"    # nothing received


def test_live_hint_needs_a_stable_problem():
    clock = FakeClock()
    t = QualityTracker(clock)
    feed(t, clock, 5, dict(GOOD, glare=True))
    assert t.live()["issue"] is None                             # too few frames yet
    feed(t, clock, 20, dict(GOOD, glare=True))
    assert t.live()["issue"] == "glare"
    feed(t, clock, 20, GOOD)
    assert t.live()["issue"] is None                             # recovered


# --------------------------------------------------------------------------- over HTTP
def test_setup_check_reports_face_glare_and_darkness(client, scene):
    sid = new_session(client)
    url = f"/api/sessions/{sid}/quality"
    ok = client.post(url, data=jpeg(noise()), content_type="image/jpeg").get_json()
    assert ok["face_found"] and ok["ok"] and ok["issues"] == []

    glare = noise()
    glare[285:315, 190:270] = 255
    glare[285:315, 330:410] = 255
    # FakeFaceMesh puts the eyes at x 200-260 and 340-400, y=300, the same place as above
    bad = client.post(url, data=jpeg(glare), content_type="image/jpeg").get_json()
    assert "glare" in bad["issues"] and not bad["ok"]

    dark = client.post(url, data=jpeg(np.full((480, 640, 3), 15, np.uint8)), content_type="image/jpeg").get_json()
    assert "dark" in dark["issues"]

    scene.face = False
    gone = client.post(url, data=jpeg(noise()), content_type="image/jpeg").get_json()
    assert gone["face_found"] is False and "no_face" in gone["issues"]


def test_setup_check_rejects_bad_images_and_unknown_sessions(client):
    sid = new_session(client)
    assert client.post(f"/api/sessions/{sid}/quality", data=b"nope", content_type="image/jpeg").status_code == 400
    assert client.post("/api/sessions/unknown/quality", data=jpeg(noise()), content_type="image/jpeg").status_code == 404


def test_preflight_tracker_is_closed_with_the_session(client):
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/quality", data=jpeg(noise()), content_type="image/jpeg")
    session = client.application.extensions["crat"].sessions.get(sid)
    mesh = session.preflight
    assert mesh is not None
    client.delete(f"/api/sessions/{sid}")
    assert mesh.closed


def test_live_state_and_results_carry_quality(client, scene, clock):
    sid = new_session(client, {"name": "T", "glasses": True})
    client.post(f"/api/sessions/{sid}/blink/start")
    last = drive_blink(client, sid, scene, clock)
    assert "quality" in last["state"] and last["result"]["quality"]["grade"] == "good"
    drive_gaze(client, sid, scene, clock)
    body = client.get(f"/api/sessions/{sid}/results").get_json()
    assert body["eye"]["quality"]["grade"] == "good" and body["gaze"]["quality"]["grade"] == "good"
    assert body["eye"]["excluded"] is None and body["overall"]["used"] == ["eye", "gaze"]
    assert body["patient"]["glasses"] is True


def test_poor_picture_is_left_out_of_the_overall_score(client, scene, clock):
    """Same run as the good one, but the camera picture is dark all the way through."""
    dark = jpeg(np.full((480, 640, 3), 15, np.uint8))
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/blink/start")
    t0 = clock()
    while clock() - t0 < 62:
        t = clock() - t0
        scene.ear = 0.12 if (t >= 6 and ((t - 6) % 3.5) < 0.2) else 0.32
        last = post_frame(client, sid, "blink", data=dark).get_json()
        clock.advance(0.1)
        if last["state"]["done"]:
            break
    drive_gaze(client, sid, scene, clock)
    body = client.get(f"/api/sessions/{sid}/results").get_json()
    assert body["eye"]["quality"]["grade"] == "poor" and body["eye"]["excluded"] == "low_quality"
    assert body["eye"]["available"] is False and body["eye"]["score"] is None
    assert body["overall"]["used"] == ["gaze"]


def test_gate_can_be_switched_off(app, client, scene, clock):
    app.extensions["crat"].config.QUALITY_GATE = False
    dark = jpeg(np.full((480, 640, 3), 15, np.uint8))
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/blink/start")
    t0 = clock()
    while clock() - t0 < 62:
        scene.ear = 0.32
        last = post_frame(client, sid, "blink", data=dark).get_json()
        clock.advance(0.1)
        if last["state"]["done"]:
            break
    body = client.get(f"/api/sessions/{sid}/results").get_json()
    assert body["eye"]["quality"]["grade"] == "poor" and body["eye"]["excluded"] is None
