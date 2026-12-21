"""How much to trust one check-in.

The band (Low ... Very high) is a hard cut of a 0-100 number. A single noisy session can land on either side of a
cut, and the three tests do not always agree. This module does not change any score. It only says whether the
result is clear enough to show a band: "ok", "limited" (show it, with the reasons) or "unclear" (say so and ask
for a repeat). The rules are rule-of-thumb values, listed in RULES, and have not been validated on patients.
"""

RULES = {
    "disagree_points": 40.0,      # used tests differ by at least this many points -> unclear
    "edge_points": 3.0,           # overall score within this many points of a band edge -> minor
    "minor_for_unclear": 3,       # this many minor reasons together -> unclear
}
BAND_EDGES = (20.0, 40.0, 60.0, 80.0)
BAND_NAMES = ("LOW", "MILD", "MODERATE", "HIGH", "VERY HIGH")

# code -> (severity, plain-language text shown to the family)
REASONS = {
    "tests_disagree": ("major", "The tests point in different directions, so one number cannot sum them up."),
    "camera_test_only": ("major", "Only an eye or gaze test was usable. These have not been checked against patients, and the voice test is missing."),
    "one_test_only": ("minor", "Only one test was used."),
    "quality_fair": ("minor", "The camera picture was only fair (light, glare or the face moving out of view)."),
    "tracking_lost": ("minor", "The face or eyes were lost for part of the gaze test."),
    "glasses": ("minor", "Glasses can cause glare and make eye tracking less exact."),
    "voice_audio_poor": ("major", "The voice recording was poor (too noisy, too quiet, distorted or too little speech), so the voice result may not be reliable."),
    "voice_audio_fair": ("minor", "The voice recording was only fair (some noise, low volume or little speech)."),
    "left_out": ("minor", "A test was left out because the picture was poor."),
    "near_band_edge": ("minor", "The score is very close to the line between two bands."),
}


def band_edge_distance(score):
    return min(abs(score - e) for e in BAND_EDGES)


def assess(overall, scores, qualities=None, excluded=None, glasses=None, tracking_lost=False):
    """overall: the compute_overall_score dict. scores: {"eye": x|None, ...} for tests that count.
    qualities: {"eye": "good|fair|poor"|None, "gaze": ..., "voice": ...}. excluded: {"eye": "low_quality", ...}."""
    qualities = qualities or {}
    excluded = excluded or {}
    if not overall or not overall.get("available"):
        return {"level": "none", "unclear": False, "reasons": [], "rules": RULES}
    used = list(overall.get("used") or [])
    vals = [float(scores[k]) for k in used if scores.get(k) is not None]
    codes = []
    if len(vals) >= 2 and max(vals) - min(vals) >= RULES["disagree_points"]:
        codes.append("tests_disagree")
    if len(used) == 1:
        codes.append("camera_test_only" if used[0] in ("eye", "gaze") else "one_test_only")
    if any(qualities.get(k) == "fair" for k in used if k in ("eye", "gaze")):
        codes.append("quality_fair")
    if "voice" in used and qualities.get("voice") == "poor":
        codes.append("voice_audio_poor")
    elif "voice" in used and qualities.get("voice") == "fair":
        codes.append("voice_audio_fair")
    if tracking_lost and "gaze" in used:
        codes.append("tracking_lost")
    if glasses and any(k in used for k in ("eye", "gaze")):
        codes.append("glasses")
    if excluded:
        codes.append("left_out")
    if band_edge_distance(float(overall["score"])) <= RULES["edge_points"]:
        codes.append("near_band_edge")
    major = [c for c in codes if REASONS[c][0] == "major"]
    minor = [c for c in codes if REASONS[c][0] == "minor"]
    if major or len(minor) >= RULES["minor_for_unclear"]:
        level = "unclear"
    elif minor:
        level = "limited"
    else:
        level = "ok"
    return {
        "level": level,
        "unclear": level == "unclear",
        "reasons": [{"code": c, "severity": REASONS[c][0], "text": REASONS[c][1]} for c in codes],
        "rules": RULES,
    }
