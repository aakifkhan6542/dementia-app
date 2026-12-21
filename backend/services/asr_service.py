"""Speech-to-text for the speech-content tasks, run on the server (no audio leaves the machine).

The default engine is faster-whisper (Whisper through CTranslate2, fine on a CPU). It is
imported only when first used, so the rest of the app runs without it.

Things to know:
* The first transcription downloads the model, so the server needs internet once.
* Whisper tidies speech: it often drops "um", "uh" and repeated words, so filler counts
  from this transcript are LOWER than what was said. For English a prompt that contains
  fillers is used to reduce this; it is not a cure.
* Whisper can invent text on silence. Voice-activity filtering is on and segments that
  look like silence are dropped, and the analysis ignores transcripts with very little
  speech or low confidence.
* Malayalam accuracy depends heavily on the model size. Measure it on your own recordings.
"""
import importlib.util
import threading

ENGLISH_PROMPT = "Umm, let me think like, hmm... Okay, here's what I'm, like, thinking."


class FasterWhisperEngine:
    def __init__(self, config):
        self.config = config
        self._model = None

    def _load(self):
        from faster_whisper import WhisperModel          # noqa: PLC0415 (lazy on purpose)
        return WhisperModel(self.config.ASR_MODEL, device=self.config.ASR_DEVICE,
                            compute_type=self.config.ASR_COMPUTE_TYPE,
                            download_root=str(self.config.ASR_MODEL_DIR))

    def loaded(self):
        return self._model is not None

    def transcribe(self, path, language):
        if self._model is None:
            self._model = self._load()
        segments, info = self._model.transcribe(
            path, language=language, beam_size=5, word_timestamps=True, vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500}, condition_on_previous_text=False,
            initial_prompt=ENGLISH_PROMPT if language == "en" else None)
        segs, words = [], []
        for s in segments:                                # a generator: the work happens here
            if getattr(s, "no_speech_prob", 0.0) > 0.6 and getattr(s, "avg_logprob", 0.0) < -1.0:
                continue
            text = (s.text or "").strip()
            if not text:
                continue
            segs.append({"start": float(s.start), "end": float(s.end), "text": text})
            for w in (s.words or []):
                words.append({"word": (w.word or "").strip(), "start": float(w.start), "end": float(w.end),
                              "prob": float(w.probability)})
        probs = [w["prob"] for w in words]
        return {"text": " ".join(s["text"] for s in segs), "segments": segs, "words": words,
                "duration": float(getattr(info, "duration", 0.0) or 0.0),
                "confidence": (sum(probs) / len(probs)) if probs else None, "language": language}


class AsrService:
    def __init__(self, config, engine_factory=None):
        self.config = config
        self._factory = engine_factory
        self._engine = None
        self._lock = threading.Lock()

    def installed(self):
        if self._factory is not None:
            return True
        try:
            return importlib.util.find_spec("faster_whisper") is not None
        except (ValueError, ImportError):
            return False

    def available(self):
        return bool(self.config.ASR_ENABLED) and self.installed()

    def status(self):
        return {"enabled": bool(self.config.ASR_ENABLED), "installed": self.installed(),
                "model": self.config.ASR_MODEL, "loaded": self._engine is not None and
                bool(getattr(self._engine, "loaded", lambda: True)())}

    @property
    def engine(self):
        if self._engine is None:
            with self._lock:
                if self._engine is None:
                    self._engine = (self._factory or (lambda: FasterWhisperEngine(self.config)))()
        return self._engine

    def transcribe(self, path, language):
        return self.engine.transcribe(path, language)
