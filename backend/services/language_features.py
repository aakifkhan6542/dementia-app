"""Language features from a speech transcript (English and Malayalam).

Pure Python, no model and no network. Input is what the speech-to-text step returns
(text, optional segments and word timestamps); output is a set of numbers plus a few
plain-language signals.

What this is, and is not
------------------------
* The features are the kind used in published studies of picture description, animal
  naming and story recall in cognitive decline: how many of the things in the picture
  were named, word variety, repeated words, filler words, vague "empty" words,
  sentence length, pauses and speech rate.
* The rule-of-thumb limits in RULES are NOT validated, least of all for Malayalam. They
  only turn the numbers into readable hints. Nothing here is a diagnosis, and nothing
  here feeds the overall score (see speech_service / scoring_service).
* Malayalam words are inflected heavily, so word lists match the START of a word. All
  word lists live in data/speech_tasks.json and need review by a native speaker.
"""
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "speech_tasks.json"

# letters, digits, Malayalam block (vowel signs and virama are not "\w"), joiners, apostrophe
TOKEN_RE = re.compile(r"[0-9A-Za-zÀ-ɏഀ-ൿ‌‍']+")
SENT_RE = re.compile(r"(?<=[.!?।])\s+|\n+")

# Older Malayalam text writes a chillu as consonant + virama + ZWJ; newer text uses one letter.
_CHILLU = {"ണ്‍": "ൺ", "ന്‍": "ൻ", "ര്‍": "ർ",
           "ല്‍": "ൽ", "ള്‍": "ൾ", "ക്‍": "ൿ"}

MIN_WORDS = {"picture": 15, "recall": 10, "fluency": 3}
LOW_ASR_CONFIDENCE = 0.40
PAUSE_S = 0.5            # a gap between words at least this long counts as a pause
LONG_PAUSE_S = 2.0
MATTR_WINDOW = 25

# Rule-of-thumb limits. id -> (applies to kinds, label, limit, 'below'|'above')
RULES = {
    "units_low":    (("picture", "recall"), "Named few of the things in the picture or story", 40.0, "below"),
    "animals_few":  (("fluency",), "Named fewer animals than is typical", 12, "below"),
    "perseveration": (("fluency",), "Repeated the same animals", 3, "atleast"),
    "empty_words":  (("picture", "recall"), "Many vague words (thing, stuff, something)", 0.12, "above"),
    "fillers":      (("picture", "recall"), "Many filler sounds (the transcript tends to under-count these)", 8.0, "above"),
    "repetition":   (("picture", "recall"), "Repeated words or phrases", 0.12, "above"),
    "slow_speech":  (("picture", "recall"), "Slow speech", 60.0, "below"),
    "long_pauses":  (("picture", "recall"), "Several long pauses", 3, "atleast"),
    "low_variety":  (("picture", "recall"), "Little variety in the words used", 0.55, "below"),
    "off_topic":    (("picture", "recall"), "Many sentences not about the picture or story", 0.5, "below"),
}

# Columns of the research export, in this order.
FEATURE_ORDER = [
    "n_words", "n_unique_words", "duration_s", "words_per_min", "mattr", "brunet_w", "honore_r",
    "repeat_ratio", "filler_count", "fillers_per_100w", "correction_count", "false_start_count",
    "empty_word_ratio", "pronoun_ratio", "n_sentences", "mean_sentence_len", "clause_markers_per_100w",
    "on_topic_ratio", "local_coherence", "pause_count", "long_pause_count", "mean_pause_s", "pause_ratio",
    "asr_confidence", "units_named", "units_total", "units_pct", "animals_unique", "animals_total",
    "perseverations", "other_words",
]


# --------------------------------------------------------------------------- text helpers
def normalize(text):
    """NFC, old-style chillu to the single letter, joiners removed, lower case."""
    text = unicodedata.normalize("NFC", text or "")
    for old, new in _CHILLU.items():
        text = text.replace(old, new)
    return text.replace("‌", "").replace("‍", "").lower()


def tokenize(text):
    return [t.strip("'") for t in TOKEN_RE.findall(normalize(text)) if t.strip("'")]


def split_sentences(text, segments=None):
    parts = [p.strip() for p in SENT_RE.split(text or "") if p and p.strip()]
    if len(parts) <= 1 and segments and len(segments) > 1:      # little punctuation: use the recogniser's own breaks
        parts = [s.get("text", "").strip() for s in segments if s.get("text", "").strip()]
    return parts


@lru_cache(maxsize=1)
def load_definitions():
    with open(DATA_FILE, encoding="utf-8") as fh:
        return json.load(fh)


def _norm_entry(entry):
    exact = entry.startswith("=")
    return exact, normalize(entry[1:] if exact else entry).split()


def _word_match(tok, word, exact, lang, depluralise):
    if exact:
        return tok == word
    if lang == "ml":
        return tok.startswith(word)
    if tok == word:
        return True
    if depluralise:
        if tok.endswith("es") and tok[:-2] == word:
            return True
        if tok.endswith("s") and tok[:-1] == word:
            return True
    return False


def find_matches(tokens, entry, lang, depluralise=False):
    """Start positions where `entry` (one word or a phrase) occurs. Returns [(start, length)]."""
    exact, words = _norm_entry(entry)
    if not words:
        return []
    n, out = len(words), []
    for i in range(len(tokens) - n + 1):
        if all(_word_match(tokens[i + k], words[k], exact if n == 1 else False, lang, depluralise) for k in range(n)):
            out.append((i, n))
    return out


def count_entries(tokens, entries, lang):
    return sum(len(find_matches(tokens, e, lang)) for e in entries)


def match_units(tokens, units, lang):
    """{unit id: times mentioned} for the units mentioned at least once."""
    hit = {}
    for u in units:
        n = sum(len(find_matches(tokens, p, lang, depluralise=True)) for p in u.get(lang, []))
        if n:
            hit[u["id"]] = n
    return hit


def match_lexicon(tokens, lexicon, lang):
    """Animal naming: [(position, canonical name)] in spoken order. Longer phrases are taken first."""
    forms = sorted(((canon, f) for canon, fs in lexicon.items() for f in fs), key=lambda cf: -len(cf[1].split()))
    covered, found = set(), []
    for canon, form in forms:
        for start, n in find_matches(tokens, form, lang, depluralise=True):
            span = set(range(start, start + n))
            if span & covered:
                continue
            covered |= span
            found.append((start, canon))
    found.sort()
    return found, covered


# --------------------------------------------------------------------------- numbers
def mattr(tokens, window=MATTR_WINDOW):
    """Moving-average type-token ratio. Less sensitive to length than the plain ratio."""
    n = len(tokens)
    if n == 0:
        return None
    if n < window:
        return len(set(tokens)) / n
    total = sum(len(set(tokens[i:i + window])) / window for i in range(n - window + 1))
    return total / (n - window + 1)


def brunet_w(tokens):
    n, v = len(tokens), len(set(tokens))
    return None if n < 2 or v < 1 else n ** (v ** -0.165)


def honore_r(tokens):
    n = len(tokens)
    if n < 2:
        return None
    counts = {}
    for t in tokens:
        counts[t] = counts.get(t, 0) + 1
    v, v1 = len(counts), sum(1 for c in counts.values() if c == 1)
    return None if v == v1 else 100.0 * math.log(n) / (1.0 - v1 / v)


def repeat_ratio(tokens):
    """Adjacent repeated words plus repeats of a two-word phrase, as a share of all words."""
    n = len(tokens)
    if n < 2:
        return 0.0
    adjacent = sum(1 for i in range(1, n) if tokens[i] == tokens[i - 1])
    seen, extra = set(), 0
    for i in range(n - 1):
        bg = (tokens[i], tokens[i + 1])
        if bg[0] == bg[1]:
            continue
        if bg in seen:
            extra += 1
        seen.add(bg)
    return min(1.0, (adjacent + extra) / n)


def pause_stats(words):
    """Pauses between words, from the recogniser's word timestamps. All None if there are none."""
    ws = [w for w in (words or []) if w.get("start") is not None and w.get("end") is not None]
    if len(ws) < 2:
        return {"pause_count": None, "long_pause_count": None, "mean_pause_s": None, "pause_ratio": None}
    gaps = [ws[i]["start"] - ws[i - 1]["end"] for i in range(1, len(ws))]
    pauses = [g for g in gaps if g >= PAUSE_S]
    span = max(ws[-1]["end"] - ws[0]["start"], 1e-6)
    return {"pause_count": len(pauses), "long_pause_count": sum(1 for g in pauses if g >= LONG_PAUSE_S),
            "mean_pause_s": (sum(pauses) / len(pauses)) if pauses else 0.0, "pause_ratio": min(1.0, sum(pauses) / span)}


def _stopset(lex, lang):
    out = set()
    for e in lex["stopwords"]:
        out.add(normalize(e[1:] if e.startswith("=") else e))
    return out


def local_coherence(sentences_tokens, stop):
    """Mean overlap (Jaccard) of content words between neighbouring sentences. Crude."""
    sets = [{t for t in s if len(t) > 2 and t not in stop} for s in sentences_tokens]
    sets = [s for s in sets if s]
    if len(sets) < 2:
        return None
    vals = [len(a & b) / len(a | b) for a, b in zip(sets, sets[1:])]
    return sum(vals) / len(vals)


def _round(v, d=3):
    return None if v is None else round(float(v), d)


# --------------------------------------------------------------------------- main entry
def analyse(task_id, task, lang, asr, defs=None):
    """Analyse one transcript.

    asr: {"text", "segments": [{"start","end","text"}], "words": [{"word","start","end","prob"}],
          "duration": seconds of audio, "confidence": mean word probability}
    """
    defs = defs or load_definitions()
    kind = task["kind"]
    lex = defs["lexicons"][lang]
    stop = _stopset(lex, lang)
    text = asr.get("text") or ""
    tokens = tokenize(text)
    n = len(tokens)
    duration = asr.get("duration")
    if not duration:
        ends = [w.get("end") for w in asr.get("words") or [] if w.get("end") is not None]
        duration = max(ends) if ends else float(task.get("duration_s") or 0)
    sentences = split_sentences(text, asr.get("segments"))
    sent_tokens = [tokenize(s) for s in sentences]

    f = {k: None for k in FEATURE_ORDER}
    f["n_words"], f["n_unique_words"] = n, len(set(tokens))
    f["duration_s"] = _round(duration, 1)
    f["words_per_min"] = _round(n / (duration / 60.0), 1) if duration else None
    f["mattr"], f["brunet_w"], f["honore_r"] = _round(mattr(tokens)), _round(brunet_w(tokens)), _round(honore_r(tokens))
    f["repeat_ratio"] = _round(repeat_ratio(tokens))
    fillers = count_entries(tokens, lex["fillers"], lang)
    corrections = count_entries(tokens, lex["corrections"], lang)
    restarts = sum(1 for a, b in zip(sent_tokens, sent_tokens[1:]) if len(a) >= 2 and len(b) >= 2 and a[:2] == b[:2])
    f["filler_count"], f["fillers_per_100w"] = fillers, _round(fillers * 100.0 / n, 2) if n else None
    f["correction_count"], f["false_start_count"] = corrections, corrections + restarts
    f["empty_word_ratio"] = _round(count_entries(tokens, lex["empty"], lang) / n) if n else None
    f["pronoun_ratio"] = _round(count_entries(tokens, lex["pronouns"], lang) / n) if n else None
    f["n_sentences"] = len(sentences)
    f["mean_sentence_len"] = _round(n / len(sentences), 1) if sentences else None
    f["clause_markers_per_100w"] = _round(count_entries(tokens, lex["clause_markers"], lang) * 100.0 / n, 2) if n else None
    f["local_coherence"] = _round(local_coherence(sent_tokens, stop))
    f.update({k: _round(v) for k, v in pause_stats(asr.get("words")).items()})
    f["asr_confidence"] = _round(asr.get("confidence"))

    units = None
    named_ids = []
    if kind in ("picture", "recall"):
        hit = match_units(tokens, task["units"], lang)
        named_ids = [u["id"] for u in task["units"] if u["id"] in hit]
        total = len(task["units"])
        units = {"total": total, "named": named_ids, "missed": [u["id"] for u in task["units"] if u["id"] not in hit],
                 "labels": {u["id"]: u["label"] for u in task["units"]}, "pct": round(len(named_ids) * 100.0 / total, 1)}
        f["units_named"], f["units_total"], f["units_pct"] = len(named_ids), total, units["pct"]
        long_sents = [s for s in sent_tokens if len(s) >= 3]
        if len(long_sents) >= 3:
            on = sum(1 for s in long_sents if match_units(s, task["units"], lang))
            f["on_topic_ratio"] = _round(on / len(long_sents))
    animals = None
    if kind == "fluency":
        found, covered = match_lexicon(tokens, task["lexicon"][lang], lang)
        seq = [c for _, c in found]
        f["animals_total"], f["animals_unique"] = len(seq), len(set(seq))
        f["perseverations"] = len(seq) - len(set(seq))
        f["units_named"], f["units_total"] = len(set(seq)), None
        skip = {i for i, t in enumerate(tokens) if t in stop or count_entries([t], lex["fillers"], lang)}
        f["other_words"] = sum(1 for i in range(n) if i not in covered and i not in skip)
        animals = {"names": list(dict.fromkeys(seq)), "repeated": sorted({c for c in seq if seq.count(c) > 1})}

    reason = None
    if n < MIN_WORDS[kind]:
        reason = "too_little_speech"
    elif f["asr_confidence"] is not None and f["asr_confidence"] < LOW_ASR_CONFIDENCE:
        reason = "low_asr_confidence"
    reliable = reason is None
    indicators = _indicators(kind, f) if reliable else []
    applicable = [r for r, (kinds, *_rest) in RULES.items() if kind in kinds] if reliable else []
    return {
        "task": task_id, "kind": kind, "language": lang, "reliable": reliable, "reason": reason,
        "transcript": text, "features": f, "units": units, "animals": animals,
        "indicators": indicators, "signals": {"fired": len(indicators), "applicable": len(applicable)},
    }


def _indicators(kind, f):
    pick = {
        "units_low": f["units_pct"], "animals_few": f["animals_unique"], "perseveration": f["perseverations"],
        "empty_words": f["empty_word_ratio"], "fillers": f["fillers_per_100w"], "repetition": f["repeat_ratio"],
        "slow_speech": f["words_per_min"], "long_pauses": f["long_pause_count"],
        "low_variety": f["mattr"] if (f["n_words"] or 0) >= 50 else None, "off_topic": f["on_topic_ratio"],
    }
    out = []
    for rid, (kinds, label, limit, direction) in RULES.items():
        if kind not in kinds:
            continue
        v = pick.get(rid)
        if v is None:
            continue
        fired = (v < limit) if direction == "below" else (v > limit) if direction == "above" else (v >= limit)
        if fired:
            out.append({"id": rid, "label": label, "value": v, "limit": limit, "direction": direction})
    return out
