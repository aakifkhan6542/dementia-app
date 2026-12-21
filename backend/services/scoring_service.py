"""Combines the three tests into the final report data.

This is gui_app.DementiaDetectionGUI.populate_results without the Tk widgets: the same
per-test scores, the optional ML models for blink/gaze (used only if the .pkl files exist
in ./core, otherwise the rule-based scores), the fused overall score and the explanation.
"""
from backend.services import certainty
from backend.services.utils import to_jsonable
from scoring import (compute_gaze_score, compute_overall_score, explain_scores, load_modality_model,
                     ml_modality_score, risk_level)


def ear_to_percent(ear):
    """gui_app.ear_to_percent: EAR -> intuitive 0-100 'eye openness'."""
    return max(0.0, min(100.0, ((ear - 0.15) / (0.38 - 0.15)) * 100.0))


def build_results(session, core_dir, quality_gate=True):
    blink = session.blink.final if (session.blink and session.blink.final) else None
    gaze = session.gaze.result if (session.gaze and session.gaze.result) else None
    voice_state = session.voice or {}
    voice = voice_state.get("result") if voice_state.get("status") == "done" else None

    # ---- eye / blink ---------------------------------------------------------
    eye_score = blink.get("risk_score") if blink else None
    eye_level = blink.get("risk_level") if blink else None
    eye_available = eye_score is not None
    eye_is_ml = False
    if eye_available:
        features = {
            "blink_rate": float(blink.get("blink_rate", 0.0)),
            "blink_variance": float(blink.get("blink_variance", 0.0)),
            "eye_openness": float(blink.get("avg_ear", 0.0)),
            "micro_sleeps": float(blink.get("micro_sleeps", 0)),
            "partial_blinks": float(blink.get("partial_blinks", 0)),
        }
        ml = ml_modality_score(load_modality_model("blink", str(core_dir)), features)
        if ml is not None:
            eye_score, eye_level, eye_is_ml = ml, risk_level(ml), True

    # ---- gaze ----------------------------------------------------------------
    gaze_info = gaze["score_info"] if gaze else {"available": False, "score": 0.0, "level": "N/A",
                                                 "factors": ["Gaze test not completed"], "breakdown": {}}
    gaze_available = bool(gaze_info.get("available"))
    gaze_score = gaze_info.get("score", 0.0)
    gaze_level = gaze_info.get("level", "N/A")
    gaze_is_ml = False
    if gaze_available:
        features = {
            "avg_reaction_time": float(gaze.get("avg_reaction_time", 0.0)),
            "avg_saccade_speed": float(gaze.get("avg_saccade_speed", 0.0)),
            "accuracy": float(gaze.get("accuracy", 0.0)),
        }
        ml = ml_modality_score(load_modality_model("gaze", str(core_dir)), features)
        if ml is not None:
            gaze_score, gaze_level, gaze_is_ml = ml, risk_level(ml), True

    # ---- picture-quality gate (not part of the original CRAT scoring) ----------
    # A camera test measured on a poor picture (glare, dark, face often out of view,
    # very low frame rate) is not counted in the overall score. Its numbers stay visible.
    blink_quality = (blink or {}).get("quality")
    gaze_quality = (gaze or {}).get("quality")
    excluded = {}
    if quality_gate and eye_available and blink_quality and blink_quality.get("grade") == "poor":
        excluded["eye"] = "low_quality"
        eye_available = False
    if quality_gate and gaze_available and gaze_quality and gaze_quality.get("grade") == "poor":
        excluded["gaze"] = "low_quality"
        gaze_available = False

    # ---- voice ---------------------------------------------------------------
    voice_score = None
    if voice:
        vp = voice.get("risk_pct")
        if isinstance(vp, (int, float)):
            voice_score = float(vp)

    overall = compute_overall_score(
        eye_score=eye_score if eye_available else None,
        gaze_score=gaze_score if gaze_available else None,
        voice_score=voice_score)

    eye_for_xai = None
    if eye_available:
        eye_for_xai = ({"risk_score": eye_score, "score_breakdown": {"blink_ml_model": eye_score}} if eye_is_ml
                       else {"risk_score": eye_score, "score_breakdown": blink.get("score_breakdown", {}) or {}})
    if gaze_available and gaze_is_ml:
        gaze_for_xai = {"available": True, "score": gaze_score, "breakdown": {"gaze_ml_model": gaze_score}}
    else:
        gaze_for_xai = gaze_info if gaze_available else None

    explanation = explain_scores(eye_result=eye_for_xai, gaze_result=gaze_for_xai,
                                 voice_result=voice, overall=overall)

    cert = certainty.assess(
        overall,
        scores={"eye": eye_score if eye_available else None, "gaze": gaze_score if gaze_available else None,
                "voice": voice_score},
        qualities={"eye": (blink_quality or {}).get("grade"), "gaze": (gaze_quality or {}).get("grade"),
                   "voice": (voice_state.get("audio_quality") or {}).get("grade")},
        excluded=excluded, glasses=(session.patient or {}).get("glasses"),
        tracking_lost=bool(gaze and gaze.get("tracking_lost")))

    return to_jsonable({
        "overall": overall,
        "certainty": cert,
        "explanation": explanation,
        "eye": {
            "available": eye_available,
            "score": eye_score if eye_available else None,
            "level": eye_level if eye_available else "N/A",
            "is_ml": eye_is_ml,
            "factors": (blink or {}).get("risk_factors", []),
            "breakdown": (blink or {}).get("score_breakdown", {}),
            "blink_rate": (blink or {}).get("blink_rate"),
            "total_blinks": (blink or {}).get("total_blinks"),
            "avg_ear": (blink or {}).get("avg_ear"),
            "openness_pct": ear_to_percent((blink or {}).get("avg_ear", 0.0)) if blink else None,
            "micro_sleeps": (blink or {}).get("micro_sleeps"),
            "partial_blinks": (blink or {}).get("partial_blinks"),
            "measurement_window_s": (blink or {}).get("measurement_window_s"),
            "completed": bool(blink and blink.get("completed")),
            "context": (blink or {}).get("context"),
            "warmup_s": (blink or {}).get("warmup_s"),
            "quality": blink_quality,
            "excluded": excluded.get("eye"),
            "ear_series": (blink or {}).get("ear_series", []),
            "blink_times": (blink or {}).get("blink_times", []),
        },
        "gaze": {
            "available": gaze_available,
            "score": gaze_score if gaze_available else None,
            "level": gaze_level if gaze_available else "N/A",
            "is_ml": gaze_is_ml,
            "factors": gaze_info.get("factors", []),
            "breakdown": gaze_info.get("breakdown", {}),
            "avg_reaction_time": (gaze or {}).get("avg_reaction_time"),
            "avg_saccade_speed": (gaze or {}).get("avg_saccade_speed"),
            "accuracy": (gaze or {}).get("accuracy"),
            "trials": (gaze or {}).get("trials", 0),
            "reaction_times": (gaze or {}).get("reaction_times", []),
            "tracking_lost": bool(gaze and gaze.get("tracking_lost")),
            "quality": gaze_quality,
            "excluded": excluded.get("gaze"),
        },
        "voice": {
            "available": voice_score is not None,
            "score": voice_score,
            "level": (voice or {}).get("risk_category", "N/A") if voice else "N/A",
            "proba": (voice or {}).get("proba"),
            "key_indicators": (voice or {}).get("key_indicators", []),
            "metrics": (voice or {}).get("metrics", {}),
            "feature_contributions": (voice or {}).get("feature_contributions", []),
            "status": voice_state.get("status", "not_started"),
            "audio_quality": voice_state.get("audio_quality"),
        },
        "speech": build_speech_block(session),
        "disclaimer": "Screening result only. It does not diagnose dementia. A clinician makes the final decision.",
    })


def build_speech_block(session):
    """Speech-content results. Reported on their own: they are NOT part of the overall score
    because no validated model exists for them yet."""
    entries = dict(session.speech or {})
    tasks, fired, applicable = {}, 0, 0
    for tid, e in entries.items():
        if e["status"] == "done":
            r = e["result"]
            tasks[tid] = dict(r, status="done")
            if r.get("reliable"):
                fired += r["signals"]["fired"]
                applicable += r["signals"]["applicable"]
        else:
            tasks[tid] = {"status": e["status"], "error": e.get("error")}
    return {
        "available": any(t["status"] == "done" for t in tasks.values()),
        "processing": any(t["status"] == "processing" for t in tasks.values()),
        "tasks": tasks,
        "signals": {"fired": fired, "applicable": applicable},
        "in_overall_score": False,
        "note": ("Shown separately from the overall score. The limits used are rule-of-thumb values, "
                 "not validated on patients, and the transcript can contain recognition errors."),
    }
