"""Compare a check-in with the same person's own earlier check-ins.

One session is noisy, and what is normal differs from person to person. So instead of only comparing with a general
range, this looks at how this person's numbers moved over time. It is stateless: the browser sends the current
check-in and the earlier ones (they are stored on the device), and nothing is kept here.

Only earlier check-ins made under the same conditions are used: same person, same glasses setting, same language,
the same place where blinks were measured, and not marked "unclear". The baseline is the median of the EARLIEST
check-ins that qualify (so slow drift is not absorbed into it). "Since last time" uses the most recent one.
The thresholds below are rule-of-thumb values and have not been validated on patients.
"""
import statistics

MIN_BASELINE = 3          # qualifying earlier check-ins needed before any comparison is made
MAX_BASELINE = 5          # the earliest this many are used for the baseline
MAX_HISTORY = 200
SIGMA_FACTOR = 2.5        # a change must exceed this many robust standard deviations ...
# ... and at least the minimum meaningful change for that measure (second value below).

# key: (label, unit, higher_is_worse | None, minimum meaningful change)
METRICS = {
    "overall": ("Overall score", "points", True, 8.0),
    "eye": ("Blink score", "points", True, 10.0),
    "gaze": ("Gaze score", "points", True, 10.0),
    "voice": ("Voice score", "points", True, 10.0),
    "blink_rate": ("Blink rate", "per min", None, 4.0),
    "eye_openness": ("Eye openness", "%", False, 8.0),
    "reaction_time": ("Gaze reaction time", "s", True, 0.15),
    "gaze_accuracy": ("Gaze accuracy", "%", False, 10.0),
    "saccade_speed": ("Eye speed", "px/s", False, 15.0),
    "picture_a_pct": ("Picture 1: parts named", "%", False, 15.0),
    "picture_b_pct": ("Picture 2: parts named", "%", False, 15.0),
    "speech_rate": ("Speech rate", "words/min", False, 20.0),
    "animals": ("Animals named in 1 min", "", False, 3.0),
    "recall_pct": ("Story: parts remembered", "%", False, 15.0),
}
LANGUAGE_METRICS = {"picture_a_pct", "picture_b_pct", "speech_rate", "animals", "recall_pct"}


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None


def _same(a, b):
    return (a or "").strip().lower() == (b or "").strip().lower()


def mismatch(current, prev):
    """Why an earlier check-in can not be used, or None."""
    if not _same(current.get("name"), prev.get("name")):
        return "other_person"
    if prev.get("certainty") == "unclear":
        return "unclear"
    if (current.get("glasses") or False) != (prev.get("glasses") or False):
        return "glasses_differ"
    if current.get("language") != prev.get("language"):
        return "language_differs"
    if (current.get("blink_context") or None) != (prev.get("blink_context") or None):
        return "blink_context_differs"
    return None


def robust_spread(values, centre):
    mad = statistics.median([abs(v - centre) for v in values])
    return 1.4826 * mad


def compare(current, history):
    history = [h for h in (history or [])[:MAX_HISTORY] if isinstance(h, dict)]
    skipped = {}
    ok = []
    for h in history:                                    # history is newest first
        why = mismatch(current, h)
        if why:
            skipped[why] = skipped.get(why, 0) + 1
        else:
            ok.append(h)
    n = len(ok)
    chronological = list(reversed(ok))                   # oldest first
    out = {"n_matching": n, "n_needed": MIN_BASELINE, "skipped": skipped, "metrics": [], "trend": "building",
           "headline": "", "caveat": ("Rule-of-thumb limits, not validated on patients. A change is a reason to repeat the "
                                      "check-in and mention it to a doctor, not a diagnosis.")}
    if current.get("certainty") == "unclear":
        out["trend"] = "unclear"
        out["headline"] = "This check-in was unclear, so it is not compared. Please repeat it."
        return out
    if n < MIN_BASELINE:
        more = MIN_BASELINE - n
        out["headline"] = (f"Building your own baseline: {n} of {MIN_BASELINE} similar check-ins so far. "
                           f"{more} more {'is' if more == 1 else 'are'} needed before changes can be shown.")
        return out
    cur = current.get("metrics") or {}
    worse = 0
    for key, (label, unit, higher_is_worse, min_change) in METRICS.items():
        c = _num(cur.get(key))
        if c is None:
            continue
        series = [_num((h.get("metrics") or {}).get(key)) for h in chronological]
        series = [v for v in series if v is not None]
        if len(series) < MIN_BASELINE:
            continue
        base_vals = series[:MAX_BASELINE]
        base = statistics.median(base_vals)
        spread = robust_spread(base_vals, base)
        limit = max(SIGMA_FACTOR * spread, min_change)
        diff = c - base
        if abs(diff) >= limit:
            direction = "higher" if diff > 0 else "lower"
            is_worse = None if higher_is_worse is None else (diff > 0) == higher_is_worse
        else:
            direction, is_worse = "same", False
        if is_worse:
            worse += 1
        out["metrics"].append({
            "key": key, "label": label, "unit": unit, "current": round(c, 2), "baseline": round(base, 2),
            "since_last": round(c - series[-1], 2), "n": len(series), "limit": round(limit, 2),
            "change": direction, "worse": is_worse,
        })
    overall = next((m for m in out["metrics"] if m["key"] == "overall"), None)
    if (overall and overall["worse"]) or worse >= 2:
        out["trend"] = "watch"
        out["headline"] = (f"{worse} measure{'s' if worse != 1 else ''} moved the unfavourable way compared with your own "
                           "earlier check-ins. Repeat in a week or two under the same conditions.")
    else:
        out["trend"] = "stable"
        out["headline"] = "Close to your own earlier check-ins."
    return out
