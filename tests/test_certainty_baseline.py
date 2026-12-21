import pytest

from backend.services import baseline, certainty
from backend.services.certainty import assess
from tests.fakes import make_wav
from tests.test_speech import new_session


def ov(score, used):
    return {"available": True, "score": score, "level": "X", "used": sorted(used)}


# ----------------------------------------------------------------------------- certainty
def test_clear_result_is_ok():
    r = assess(ov(30, ["eye", "gaze", "voice"]), {"eye": 28, "gaze": 35, "voice": 29}, {"eye": "good", "gaze": "good"})
    assert r["level"] == "ok" and r["reasons"] == [] and not r["unclear"]


def test_nothing_to_assess():
    assert assess({"available": False}, {})["level"] == "none"
    assert assess(None, {})["level"] == "none"


def test_tests_that_disagree_make_it_unclear():
    r = assess(ov(50, ["eye", "voice"]), {"eye": 10, "voice": 55})
    assert r["unclear"] and r["reasons"][0]["code"] == "tests_disagree"
    assert not assess(ov(50, ["eye", "voice"]), {"eye": 20, "voice": 59})["unclear"]       # 39 apart: not enough


def test_a_camera_test_alone_is_unclear_but_voice_alone_is_only_limited():
    assert assess(ov(45, ["gaze"]), {"gaze": 45}, {"gaze": "good"})["level"] == "unclear"
    r = assess(ov(45, ["voice"]), {"voice": 45})
    assert r["level"] == "limited" and [x["code"] for x in r["reasons"]] == ["one_test_only"]


def test_minor_reasons_add_up():
    base = dict(overall=ov(45, ["eye", "gaze", "voice"]), scores={"eye": 40, "gaze": 50, "voice": 45})
    assert assess(**base, qualities={"eye": "fair"})["level"] == "limited"
    two = assess(**base, qualities={"eye": "fair"}, glasses=True)
    assert two["level"] == "limited" and len(two["reasons"]) == 2
    three = assess(**base, qualities={"eye": "fair"}, glasses=True, tracking_lost=True)
    assert three["level"] == "unclear"


def test_glasses_only_matter_when_a_camera_test_counted():
    assert assess(ov(45, ["voice"]), {"voice": 45}, glasses=True)["level"] == "limited"       # only "one test"
    codes = [x["code"] for x in assess(ov(45, ["voice"]), {"voice": 45}, glasses=True)["reasons"]]
    assert "glasses" not in codes


def test_band_edge_and_left_out_tests():
    r = assess(ov(41.5, ["eye", "gaze", "voice"]), {"eye": 40, "gaze": 41, "voice": 43})
    assert [x["code"] for x in r["reasons"]] == ["near_band_edge"] and r["level"] == "limited"
    r = assess(ov(30, ["gaze", "voice"]), {"gaze": 28, "voice": 32}, excluded={"eye": "low_quality"})
    assert [x["code"] for x in r["reasons"]] == ["left_out"]
    assert certainty.band_edge_distance(19.0) == 1.0 and certainty.band_edge_distance(50) == 10.0


# ----------------------------------------------------------------------------- baseline
def rec(**kw):
    base = dict(name="Asha", glasses=False, language="en", blink_context="voice", certainty="ok", metrics={})
    base.update(kw)
    return base


def hist(*scores, **kw):
    """Newest first, like the app stores it."""
    return [rec(metrics={"overall": s, "voice": s + 2, "eye_openness": 70}, **kw) for s in scores]


def test_building_a_baseline_until_three_similar_checkins():
    cur = rec(metrics={"overall": 30})
    r = baseline.compare(cur, hist(28, 27))
    assert r["trend"] == "building" and r["n_matching"] == 2 and r["metrics"] == []
    assert "1 more is needed" in r["headline"]
    assert baseline.compare(cur, [])["n_matching"] == 0


def test_stable_when_close_to_own_baseline():
    r = baseline.compare(rec(metrics={"overall": 31, "voice": 33, "eye_openness": 69}), hist(30, 29, 28, 27))
    assert r["trend"] == "stable"
    m = {x["key"]: x for x in r["metrics"]}
    assert m["overall"]["change"] == "same" and m["overall"]["n"] == 4 and set(m) == {"overall", "voice", "eye_openness"}


def test_a_clear_worsening_is_flagged_and_uses_the_earliest_checkins():
    # newest first: the person has crept up; the earliest five are 20, 21, 22, 26, 30 -> baseline 22
    h = hist(34, 30, 26, 22, 21, 20)
    r = baseline.compare(rec(metrics={"overall": 38}), h)
    m = {x["key"]: x for x in r["metrics"]}["overall"]
    assert m["baseline"] == 22.0 and m["change"] == "higher" and m["worse"] is True
    assert m["since_last"] == 4.0 and r["trend"] == "watch"


def test_improvement_and_direction_of_each_measure():
    r = baseline.compare(rec(metrics={"overall": 10, "eye_openness": 40}), hist(30, 30, 30))
    m = {x["key"]: x for x in r["metrics"]}
    assert m["overall"]["change"] == "lower" and m["overall"]["worse"] is False
    assert m["eye_openness"]["change"] == "lower" and m["eye_openness"]["worse"] is True      # less open is the worse way
    assert r["trend"] == "stable"                                                               # one worse measure that is not the overall score


def test_two_worse_measures_raise_the_flag():
    r = baseline.compare(rec(metrics={"overall": 33, "voice": 60, "eye_openness": 40}), hist(30, 30, 30))
    assert r["trend"] == "watch"


def test_small_changes_below_the_minimum_are_ignored():
    r = baseline.compare(rec(metrics={"overall": 36}), hist(30, 30, 30))           # +6 < 8
    assert {x["key"]: x for x in r["metrics"]}["overall"]["change"] == "same"
    r = baseline.compare(rec(metrics={"overall": 39}), hist(30, 30, 30))           # +9 >= 8
    assert {x["key"]: x for x in r["metrics"]}["overall"]["change"] == "higher"


def test_noisy_person_needs_a_bigger_change():
    h = [rec(metrics={"overall": v}) for v in (50, 20, 35, 10, 40)]                # wide spread
    r = baseline.compare(rec(metrics={"overall": 52}), h)
    assert {x["key"]: x for x in r["metrics"]}["overall"]["change"] == "same"


def test_only_similar_checkins_are_used_and_the_skips_are_counted():
    cur = rec()
    h = (hist(30, 30, 30) + hist(30, name="Ravi") + hist(30, glasses=True) + hist(30, language="ml")
         + hist(30, blink_context=None) + hist(30, certainty="unclear"))
    r = baseline.compare(cur, h)
    assert r["n_matching"] == 3
    assert r["skipped"] == {"other_person": 1, "glasses_differ": 1, "language_differs": 1,
                            "blink_context_differs": 1, "unclear": 1}
    assert baseline.compare(rec(name=" ASHA "), hist(30, 30, 30))["n_matching"] == 3        # names match ignoring case/space


def test_an_unclear_current_checkin_is_not_compared():
    r = baseline.compare(rec(certainty="unclear", metrics={"overall": 70}), hist(30, 30, 30))
    assert r["trend"] == "unclear" and r["metrics"] == []


def test_missing_values_are_skipped():
    h = [rec(metrics={"overall": 30}), rec(metrics={"overall": 30, "voice": 40}), rec(metrics={"overall": 30})]
    r = baseline.compare(rec(metrics={"overall": 30, "voice": 40, "gaze": None}), h)
    assert {x["key"] for x in r["metrics"]} == {"overall"}                           # voice has only 1 earlier value


# ----------------------------------------------------------------------------- HTTP
def test_trends_endpoint(client):
    body = {"current": rec(metrics={"overall": 38, "bogus": 5, "voice": "x", "gaze": True}),
            "history": hist(22, 21, 20)}
    r = client.post("/api/trends", json=body)
    assert r.status_code == 200
    j = r.get_json()
    assert j["trend"] == "watch" and [m["key"] for m in j["metrics"]] == ["overall"]


def test_trends_endpoint_validation(client):
    assert client.post("/api/trends", json={}).status_code == 400
    assert client.post("/api/trends", data="x", content_type="text/plain").status_code == 400
    assert client.post("/api/trends", json={"current": 5}).get_json()["error"]["code"] == "invalid_field"
    assert client.post("/api/trends", json={"current": rec(), "history": "no"}).status_code == 400
    assert client.post("/api/trends", json={"current": rec(), "history": [rec()] * 201}).get_json()["error"]["code"] == "too_many"
    assert client.post("/api/trends", json={"current": rec(), "history": [5]}).status_code == 400
    ok = client.post("/api/trends", json={"current": rec()})
    assert ok.status_code == 200 and ok.get_json()["trend"] == "building"            # history is optional


def test_results_carry_the_certainty_block(client):
    import time
    sid = new_session(client)
    assert client.get(f"/api/sessions/{sid}/results").get_json()["certainty"]["level"] == "none"
    client.post(f"/api/sessions/{sid}/voice", data=make_wav(15), content_type="audio/wav")
    for _ in range(300):
        if client.get(f"/api/sessions/{sid}/voice").get_json()["status"] in ("done", "error"):
            break
        time.sleep(0.3)
    c = client.get(f"/api/sessions/{sid}/results").get_json()["certainty"]
    assert c["level"] in ("limited", "unclear") and c["reasons"][0]["code"] in ("one_test_only", "near_band_edge")
    assert c["rules"]["disagree_points"] == 40.0
