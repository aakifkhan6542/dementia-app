import json
import time
import unicodedata

import joblib
import numpy as np
import pytest

from backend.services import language_features as lf
from backend.services.speech_service import LanguageModels
from tests.fakes import make_wav, transcript

DEFS = lf.load_definitions()
T = DEFS["tasks"]

EN_FULL = ("There is a house and a tree. A woman is drawing water from the well. A boy is flying a kite "
           "and the dog is running around. The sun is shining.")
ML_FULL = ("ഒരു വീട് ഉണ്ട്. വീടിന്റെ അടുത്ത് ഒരു മരം ഉണ്ട്. ഒരു സ്ത്രീ കിണറ്റിൽ നിന്ന് വെള്ളം എടുക്കുന്നു. "
           "ഒരു കുട്ടി പട്ടം പറത്തുന്നു. ഒരു നായയും ഉണ്ട്. സൂര്യൻ ഉദിച്ചിട്ടുണ്ട്.")


def run(task_id, lang, asr):
    return lf.analyse(task_id, T[task_id], lang, asr, DEFS)


# --------------------------------------------------------------------------- definitions
def test_definitions_are_complete():
    for tid, t in T.items():
        assert t["kind"] in ("picture", "fluency", "recall") and t["duration_s"] > t["min_s"] > 0
        for u in t.get("units", []):
            for lang in ("en", "ml"):
                assert u[lang] and all(isinstance(p, str) and p.strip() for p in u[lang]), (tid, u["id"], lang)
        if t["kind"] == "recall":
            assert t["story"]["en"] and t["story"]["ml"]
        if t["kind"] == "fluency":
            for lang in ("en", "ml"):
                assert len(t["lexicon"][lang]) >= 40
                assert all(forms and all(f.strip() for f in forms) for forms in t["lexicon"][lang].values())
    for lang in ("en", "ml"):
        assert set(DEFS["lexicons"][lang]) == {"fillers", "corrections", "empty", "pronouns", "clause_markers", "stopwords"}
    ids = [u["id"] for t in T.values() for u in t.get("units", [])]
    assert all(" " not in i for i in ids)


def test_each_unit_is_recognised_in_a_natural_sentence():
    """Every unit of every picture/recall task must be hit by at least one of its own words, per language."""
    for tid, t in T.items():
        for u in t.get("units", []):
            for lang in ("en", "ml"):
                for pat in u[lang]:
                    word = pat[1:] if pat.startswith("=") else pat
                    hit = lf.match_units(lf.tokenize(word), [u], lang)
                    assert u["id"] in hit, (tid, u["id"], lang, pat)


# --------------------------------------------------------------------------- tokenising
def test_malayalam_words_are_not_split_at_vowel_signs():
    assert lf.tokenize("വീടിന്റെ അടുത്ത്") == ["വീടിന്റെ", "അടുത്ത്"]
    assert lf.tokenize("Hello, it's a dog!") == ["hello", "it's", "a", "dog"]


def test_old_style_chillu_is_normalised():
    old = "മീന്‍"                         # ന + virama + ZWJ
    assert lf.normalize(old) == unicodedata.normalize("NFC", "മീൻ")
    assert lf.tokenize("രാജന്‍ പോയി")[0] == "രാജൻ"


def test_sentences_fall_back_to_segments_when_unpunctuated():
    segs = [{"text": "one two three"}, {"text": "four five six"}]
    assert lf.split_sentences("one two three four five six", segs) == ["one two three", "four five six"]
    assert lf.split_sentences("One. Two! Three?") == ["One.", "Two!", "Three?"]


# --------------------------------------------------------------------------- picture description
def test_english_picture_names_every_unit():
    r = run("picture_a", "en", transcript(EN_FULL))
    assert r["units"]["pct"] == 100.0 and r["units"]["missed"] == []
    assert r["reliable"] and r["features"]["n_words"] == 31


def test_malayalam_picture_names_every_unit():
    r = run("picture_a", "ml", transcript(ML_FULL))
    assert r["units"]["missed"] == [], r["units"]
    assert r["features"]["n_sentences"] == 6


def test_sparse_description_names_few_and_raises_a_signal():
    text = "There is a house. And there are some things, stuff, you know. Something is happening in the thing."
    r = run("picture_a", "en", transcript(text, duration=55))
    assert r["units"]["named"] == ["house"] and r["units"]["pct"] == 10.0
    ids = {i["id"] for i in r["indicators"]}
    assert {"units_low", "slow_speech"} <= ids and "empty_words" in ids
    assert r["signals"]["fired"] == len(r["indicators"]) and r["signals"]["applicable"] >= 8


def test_well_is_not_the_discourse_word():
    r = run("picture_a", "en", transcript("Well, I think there is a dog and a tree and a boy playing outside today"))
    assert "well" not in r["units"]["named"] and "dog" in r["units"]["named"]


def test_malayalam_fish_and_the_name_meena_are_kept_apart():
    fish = run("recall", "ml", transcript("അയാൾ മീൻ വാങ്ങി, മീനും ചായയും " * 2, duration=30))
    assert "fish" in fish["units"]["named"] and "wife" not in fish["units"]["named"]
    wife = run("recall", "ml", transcript("അയാൾ ഭാര്യ മീനയുടെ അടുത്തേക്ക് പോയി. മീന കാത്തിരുന്നു.", duration=30))
    assert "wife" in wife["units"]["named"] and "fish" not in wife["units"]["named"]


# --------------------------------------------------------------------------- features
def test_lexical_diversity_measures():
    assert lf.mattr(["a"] * 30) == pytest.approx(1 / 25)
    varied = [f"w{i}" for i in range(60)]
    assert lf.mattr(varied) == pytest.approx(1.0)
    assert lf.mattr(["a", "b", "a"]) == pytest.approx(2 / 3)          # shorter than the window: plain ratio
    assert lf.mattr([]) is None
    assert lf.honore_r(varied) is None                                 # every word once: undefined
    assert lf.honore_r(["a", "a", "b", "c", "c"]) is not None
    assert lf.brunet_w(varied) < lf.brunet_w(["a"] * 59 + ["b"])        # richer text has the lower W


def test_repetition_fillers_and_corrections():
    assert lf.repeat_ratio(["the", "the", "dog", "dog", "ran"]) == pytest.approx(2 / 5)
    assert lf.repeat_ratio("a b c a b c a b".split()) > 0
    assert lf.repeat_ratio(["x"]) == 0.0
    r = run("picture_a", "en", transcript("Um the dog uh the dog is, you know, I mean the cat, hmm sorry the cat is here today now",
                                          duration=30))
    f = r["features"]
    assert f["filler_count"] == 4                       # um, uh, you know, hmm
    assert f["correction_count"] == 2                   # i mean, sorry
    assert f["repeat_ratio"] > 0


def test_restart_of_a_sentence_counts_as_false_start():
    r = run("picture_a", "en", transcript("The boy is flying. The boy is flying a kite today in the field near here."))
    assert r["features"]["false_start_count"] == 1


def test_pauses_come_from_word_timestamps():
    t = transcript("one two three four five six seven eight nine ten", gap_after={2: 0.8, 5: 2.5, 7: 0.2})
    p = lf.pause_stats(t["words"])
    assert p["pause_count"] == 2 and p["long_pause_count"] == 1
    assert p["mean_pause_s"] == pytest.approx((0.9 + 2.6) / 2, abs=0.01)   # fake words sit 0.1 s apart already
    assert 0 < p["pause_ratio"] < 1
    assert lf.pause_stats([])["pause_count"] is None


def test_speech_rate_and_sentence_length():
    r = run("picture_a", "en", transcript(" ".join(["dog"] * 60) + ".", duration=30))
    assert r["features"]["words_per_min"] == pytest.approx(120.0)
    assert r["features"]["mean_sentence_len"] == 60.0


def test_missing_timestamps_give_none_not_zero():
    r = run("picture_a", "en", {"text": EN_FULL, "duration": 55})
    assert r["features"]["pause_count"] is None and r["features"]["asr_confidence"] is None


# --------------------------------------------------------------------------- reliability gate
def test_too_little_speech_is_flagged_and_gives_no_signals():
    r = run("picture_a", "en", transcript("Thank you."))
    assert r["reliable"] is False and r["reason"] == "too_little_speech"
    assert r["indicators"] == [] and r["signals"] == {"fired": 0, "applicable": 0}


def test_low_asr_confidence_is_flagged():
    r = run("picture_a", "en", transcript(EN_FULL, confidence=0.2))
    assert r["reliable"] is False and r["reason"] == "low_asr_confidence"


def test_empty_transcript_does_not_crash():
    for tid in T:
        r = run(tid, "en", {"text": "", "duration": 30})
        assert r["reliable"] is False and r["features"]["n_words"] == 0


# --------------------------------------------------------------------------- animal naming
def test_animal_naming_counts_unique_animals_and_repeats():
    text = "dog cat cow elephant polar bear lion lion tiger dogs monkey snake crow um table"
    r = run("fluency", "en", transcript(text, duration=60))
    f = r["features"]
    assert f["animals_unique"] == 10 and f["animals_total"] == 12 and f["perseverations"] == 2
    assert "bear" in r["animals"]["names"] and set(r["animals"]["repeated"]) == {"dog", "lion"}
    assert f["other_words"] == 1                       # "table"; the filler is not counted
    assert r["reliable"]


def test_animal_naming_flags_few_animals():
    r = run("fluency", "en", transcript("dog cat cow dog", duration=60))
    assert {i["id"] for i in r["indicators"]} == {"animals_few"}


def test_malayalam_animal_naming():
    r = run("fluency", "ml", transcript("ആന കടുവ പൂച്ച നായ പശു ആന കുതിര പാമ്പ് മയിൽ", duration=60))
    assert r["features"]["animals_unique"] == 8 and r["features"]["perseverations"] == 1


# --------------------------------------------------------------------------- story recall
def test_story_recall_percentage():
    retell = "Rajan went to the market to buy fish. It rained so he stood under a roof. The shopkeeper gave him tea."
    r = run("recall", "en", transcript(retell, duration=30))
    assert set(r["units"]["named"]) == {"rajan", "market", "fish", "rain", "shelter", "shopkeeper", "tea"}
    assert r["units"]["pct"] == pytest.approx(7 / 12 * 100, abs=0.1)


def test_story_text_contains_its_own_units():
    for lang in ("en", "ml"):
        r = run("recall", lang, transcript(T["recall"]["story"][lang], duration=30))
        assert r["units"]["missed"] == [], (lang, r["units"]["missed"])


# --------------------------------------------------------------------------- optional trained model
def test_language_model_hook(tmp_path):
    from sklearn.linear_model import LogisticRegression
    X = np.array([[10.0], [20.0], [80.0], [90.0]])
    clf = LogisticRegression().fit(X, [0, 0, 1, 1])
    path = tmp_path / "lm.pkl"
    joblib.dump({"picture_a": {"model": clf, "features": ["words_per_min"], "impute": {"words_per_min": 50.0}}}, path)
    lm = LanguageModels(path)
    hi = lm.score("picture_a", {"words_per_min": 95.0})
    lo = lm.score("picture_a", {"words_per_min": 5.0})
    assert hi > 50 > lo
    assert lm.score("picture_a", {"words_per_min": None}) is not None        # imputed
    assert lm.score("fluency", {}) is None                                   # no model for this task
    assert LanguageModels(tmp_path / "missing.pkl").score("picture_a", {}) is None
    (tmp_path / "bad.pkl").write_bytes(b"not a pickle")
    assert LanguageModels(tmp_path / "bad.pkl").score("picture_a", {}) is None


# --------------------------------------------------------------------------- HTTP
def new_session(client, patient=None):
    return client.post("/api/sessions", json={"patient": patient or {}}).get_json()["session_id"]


def wait_speech(client, sid, task, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        body = client.get(f"/api/sessions/{sid}/speech/{task}").get_json()
        if body["status"] in ("done", "error", "unavailable"):
            return body
        time.sleep(0.1)
    raise AssertionError("speech analysis did not finish")


def post_speech(client, sid, task, wav=None, lang=None):
    url = f"/api/sessions/{sid}/speech/{task}" + (f"?lang={lang}" if lang else "")
    return client.post(url, data=wav if wav is not None else make_wav(12), content_type="audio/wav")


def test_tasks_endpoint_gives_story_but_not_scoring_lists(client):
    en = client.get("/api/speech/tasks").get_json()
    assert set(en["tasks"]) == set(T) and en["language"] == "en"
    assert en["tasks"]["recall"]["story"] == T["recall"]["story"]["en"]
    assert "units" not in json.dumps(en) and "lexicon" not in json.dumps(en)
    ml = client.get("/api/speech/tasks?lang=ml").get_json()
    assert ml["tasks"]["recall"]["story"] == T["recall"]["story"]["ml"]
    assert client.get("/api/speech/tasks?lang=xx").status_code == 400


def test_speech_task_end_to_end(client, asr_engine):
    asr_engine.reply = transcript("dog cat cow elephant lion tiger monkey snake crow horse goat sheep pig rat bat frog",
                                  duration=60)
    sid = new_session(client)
    assert client.get(f"/api/sessions/{sid}/speech/fluency").get_json() == {"status": "not_started"}
    r = post_speech(client, sid, "fluency", lang="en")
    assert r.status_code == 202 and r.get_json() == {"status": "processing"}
    body = wait_speech(client, sid, "fluency")
    assert body["status"] == "done", body
    res = body["result"]
    assert res["features"]["animals_unique"] == 16 and res["reliable"] and res["indicators"] == []
    assert res["transcript"].startswith("dog cat")
    call = asr_engine.calls[-1]
    assert call["language"] == "en" and call["file_existed"]
    import os
    assert not os.path.exists(call["path"])                       # temp recording is deleted
    all_ = client.get(f"/api/sessions/{sid}/speech").get_json()["tasks"]
    assert set(all_) == {"fluency"} and all_["fluency"]["status"] == "done"


def test_speech_language_defaults_to_the_patient_language(client, asr_engine):
    asr_engine.reply = transcript("ആന കടുവ പൂച്ച", duration=30)
    sid = new_session(client, {"language": "ml"})
    post_speech(client, sid, "fluency")
    wait_speech(client, sid, "fluency")
    assert asr_engine.calls[-1]["language"] == "ml"
    assert client.post("/api/sessions", json={"patient": {"language": "fr"}}).status_code == 400


def test_speech_validation_errors(client):
    sid = new_session(client)
    assert post_speech(client, sid, "nope").status_code == 404
    assert post_speech(client, sid, "picture_a").get_json()["error"]["code"] == "use_voice_endpoint"
    assert post_speech(client, sid, "fluency", wav=b"").get_json()["error"]["code"] == "empty_audio"
    assert post_speech(client, sid, "fluency", wav=b"x" * 100).get_json()["error"]["code"] == "invalid_audio_format"
    assert post_speech(client, sid, "fluency", wav=make_wav(2)).get_json()["error"]["code"] == "audio_too_short"
    assert post_speech(client, sid, "fluency", lang="xx").status_code == 400
    assert client.get(f"/api/sessions/{sid}/speech/nope").status_code == 404
    assert client.post("/api/sessions/unknown/speech/fluency", data=make_wav(12)).status_code == 404
    client.application.extensions["crat"].config.SPEECH_MAX_SECONDS = 5
    assert post_speech(client, sid, "fluency").get_json()["error"]["code"] == "audio_too_long"


def test_speech_unavailable_without_the_engine(client):
    client.application.extensions["crat"].config.ASR_ENABLED = False
    sid = new_session(client)
    r = post_speech(client, sid, "recall")
    assert r.status_code == 503 and r.get_json()["error"]["code"] == "asr_unavailable"
    health = client.get("/api/health").get_json()["capabilities"]["asr"]
    assert health["enabled"] is False


def test_engine_failure_becomes_an_error_status(client, asr_engine):
    asr_engine.fail_with = "model could not be loaded"
    sid = new_session(client)
    post_speech(client, sid, "recall")
    body = wait_speech(client, sid, "recall")
    assert body["status"] == "error" and "model could not be loaded" in body["error"]
    asr_engine.fail_with = None
    post_speech(client, sid, "recall")                           # can try again
    assert wait_speech(client, sid, "recall")["status"] == "done"


def test_second_upload_while_processing_is_rejected(client, asr_engine):
    import threading
    gate = threading.Event()
    asr_engine.reply = lambda path, lang: (gate.wait(10), transcript("dog cat cow"))[1]
    sid = new_session(client)
    assert post_speech(client, sid, "fluency").status_code == 202
    r = post_speech(client, sid, "fluency")
    assert r.status_code == 409 and r.get_json()["error"]["code"] == "speech_busy"
    gate.set()
    assert wait_speech(client, sid, "fluency")["status"] == "done"


def test_transcript_can_be_withheld(client, asr_engine):
    client.application.extensions["crat"].config.RETURN_TRANSCRIPT = False
    asr_engine.reply = transcript("dog cat cow elephant", duration=30)
    sid = new_session(client)
    post_speech(client, sid, "fluency")
    res = wait_speech(client, sid, "fluency")["result"]
    assert res["transcript"] is None and res["features"]["animals_unique"] == 4


def test_feature_csv_is_written_only_when_switched_on(client, asr_engine, tmp_path):
    asr_engine.reply = transcript("dog cat cow elephant", duration=30)
    cfg = client.application.extensions["crat"].config
    sid = new_session(client)
    post_speech(client, sid, "fluency"); wait_speech(client, sid, "fluency")
    assert not (cfg.DATA_DIR / "speech_features.csv").exists()
    cfg.LOG_SPEECH_FEATURES = True
    post_speech(client, sid, "fluency"); wait_speech(client, sid, "fluency")
    rows = (cfg.DATA_DIR / "speech_features.csv").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 2 and rows[0].startswith("utc_time,task,language,reliable,n_words")
    assert "dog cat" not in "".join(rows)                         # numbers only, never the transcript


def test_results_include_speech_but_not_in_the_overall_score(client, asr_engine):
    asr_engine.reply = transcript(EN_FULL, duration=55)
    sid = new_session(client)
    post_speech(client, sid, "picture_b")
    wait_speech(client, sid, "picture_b")
    body = client.get(f"/api/sessions/{sid}/results").get_json()
    sp = body["speech"]
    assert sp["available"] and sp["in_overall_score"] is False and not sp["processing"]
    assert sp["tasks"]["picture_b"]["status"] == "done"
    assert body["overall"]["available"] is False                  # speech alone never makes an overall score
    assert sp["signals"]["applicable"] > 0
    json.dumps(body)


def test_results_speech_block_when_nothing_was_recorded(client):
    sid = new_session(client)
    sp = client.get(f"/api/sessions/{sid}/results").get_json()["speech"]
    assert sp["available"] is False and sp["tasks"] == {} and sp["signals"] == {"fired": 0, "applicable": 0}


def test_deleting_the_session_during_analysis_is_safe(client, asr_engine):
    import threading
    gate = threading.Event()
    asr_engine.reply = lambda path, lang: (gate.wait(10), transcript("dog cat cow"))[1]
    sid = new_session(client)
    post_speech(client, sid, "fluency")
    client.delete(f"/api/sessions/{sid}")
    gate.set()
    time.sleep(0.5)                                               # worker finishes without raising
    assert client.get(f"/api/sessions/{sid}/speech/fluency").status_code == 404


# --------------------------------------------------------------------------- picture_a rides on the voice test
def test_voice_recording_is_also_transcribed(client, asr_engine):
    asr_engine.reply = transcript(EN_FULL, duration=20)
    sid = new_session(client, {"language": "en"})
    r = client.post(f"/api/sessions/{sid}/voice", data=make_wav(20), content_type="audio/wav")
    assert r.status_code == 202
    assert client.get(f"/api/sessions/{sid}/speech/picture_a").get_json()["status"] in ("processing", "done")
    body = wait_speech(client, sid, "picture_a", timeout=120)
    assert body["status"] == "done", body
    assert body["result"]["units"]["pct"] == 100.0 and body["result"]["task"] == "picture_a"
    voice = client.get(f"/api/sessions/{sid}/voice").get_json()
    assert voice["status"] == "done"                                # the original voice result is unaffected
    results = client.get(f"/api/sessions/{sid}/results").get_json()
    assert results["voice"]["available"] and results["speech"]["tasks"]["picture_a"]["status"] == "done"
    assert results["overall"]["used"] == ["voice"]                  # speech content does not change the overall score


def test_voice_test_still_works_when_speech_to_text_is_off(client):
    client.application.extensions["crat"].config.ASR_ENABLED = False
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/voice", data=make_wav(15), content_type="audio/wav")
    t0 = time.time()
    while time.time() - t0 < 120:
        v = client.get(f"/api/sessions/{sid}/voice").get_json()
        if v["status"] in ("done", "error"):
            break
        time.sleep(0.3)
    assert v["status"] == "done"
    sp = client.get(f"/api/sessions/{sid}/speech/picture_a").get_json()
    assert sp["status"] == "unavailable" and "not installed" in sp["error"]


def test_engine_failure_on_the_voice_recording_does_not_hurt_the_voice_result(client, asr_engine):
    asr_engine.fail_with = "boom"
    sid = new_session(client)
    client.post(f"/api/sessions/{sid}/voice", data=make_wav(15), content_type="audio/wav")
    body = wait_speech(client, sid, "picture_a", timeout=120)
    assert body["status"] == "error" and "boom" in body["error"]
    assert client.get(f"/api/sessions/{sid}/voice").get_json()["status"] == "done"


def test_voice_upload_language_can_be_chosen_per_request(client, asr_engine):
    asr_engine.reply = transcript(EN_FULL, duration=20)
    sid = new_session(client, {"language": "en"})
    assert client.post(f"/api/sessions/{sid}/voice?lang=xx", data=make_wav(20), content_type="audio/wav").status_code == 400
    assert client.post(f"/api/sessions/{sid}/voice?lang=ml", data=make_wav(20), content_type="audio/wav").status_code == 202
    wait_speech(client, sid, "picture_a", timeout=120)
    assert asr_engine.calls[-1]["language"] == "ml"
