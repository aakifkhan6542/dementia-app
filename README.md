# Dementia App

Web UI plus Flask backend for the CRAT screening tests (blink, gaze, voice) and language tasks. The algorithms are the
original files from `dementia-detection` (in `core/`); this project wraps them in an API and a browser UI.
The questionnaire is not included yet.

## Run
```
python3.12 -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python server.py
```
Open **http://localhost:5000** (use `localhost`, not an IP address: browsers only allow camera and
microphone on localhost or HTTPS). Allow camera and microphone when asked.

## Layout
```
server.py              single entry point
backend/               config, errors, middleware/, routes/, controllers/, services/
core/                  original CRAT modules (scoring, blink engine, voice model + .pkl files)
frontend/              index.html + static/ (styles.css, api.js, capture.js, views.js, app.js)
tests/                 pytest suite (fake face trackers, no camera needed)
```
Request flow: route -> middleware (session loader, validators) -> controller -> service -> core.

## API (all under /api)
| Method | Path | Purpose |
|---|---|---|
| GET | /health | server and capability check |
| POST/GET/DELETE | /sessions, /sessions/<id> | create, inspect, delete a session |
| POST | /sessions/<id>/blink/start, /frame, /stop; GET /blink | blink analysis (frames are raw JPEG bodies). `start` takes an optional JSON body `{"context": "voice"}`; without it the old stand-alone 1-minute run is used |
| POST | /sessions/<id>/gaze/start, /frame, /stop; GET /gaze | gaze test |
| POST / GET | /sessions/<id>/voice | upload WAV (202, optional `?lang=`), poll status/result. The same recording is also transcribed as `picture_a` |
| POST | /sessions/<id>/quality | set-up picture check (one JPEG frame) |
| POST | /trends | compare a check-in with the person's own earlier ones (stateless) |
| GET | /sessions/<id>/results | combined score, explanation, per-test details, and a separate `speech` block |
| GET | /speech/tasks?lang=en\|ml | task lengths and the story text (no scoring word lists) |
| POST / GET | /sessions/<id>/speech/<task> | `fluency`, `recall`, `picture_b`: upload WAV (202), poll status/result. `?lang=en\|ml` |
| GET | /sessions/<id>/speech | status of every language task |

## Picture-quality gate
While the gaze test and the voice task (where blinks are measured) run, `backend/services/quality.py` measures glare on the eye regions (glasses), light,
sharpness, whether the face stays in view and the camera frame rate. The set-up step runs the same check
(`POST /sessions/<id>/quality`). A test whose picture is graded *poor* is left out of the overall score and the
person is asked to repeat it. Glasses are not detected automatically; the person says whether they wear them
(stored with the session and shown on the report). The thresholds are starting values and need tuning on real
recordings. Set `CRAT_QUALITY_GATE=0` to count every test regardless.

## Language and spoken instructions
Check-in text is English or Malayalam (`frontend/static/i18n.js`; have a native speaker review the Malayalam) and is
read aloud with the browser's voice. Malayalam needs a Malayalam voice on the device; otherwise the text is shown but
not spoken. You can add your own recordings, see `frontend/static/audio/README.txt`.

## Result confidence and your own baseline
**Unclear results.** `backend/services/certainty.py` does not change any score. It decides whether a result is clear
enough to show a band, and `GET /sessions/<id>/results` returns it as `certainty` (`ok`, `limited`, `unclear`, with
plain-language reasons). Unclear when: the used tests differ by 40 points or more, or only an eye/gaze test was
usable (neither has been checked against patients), or three smaller problems add up (only one test, picture quality
"fair", face lost during gaze, glasses, a test left out for poor quality, score within 3 points of a band edge).
The app then shows "Unclear, please repeat" instead of the band. The numbers (`RULES`) are rule-of-thumb values.

**Own baseline.** One session is noisy and what is normal differs between people, so each check-in is also compared with
that person's earlier ones. `POST /api/trends` is stateless: the browser sends the current check-in and the earlier
ones (stored on the device) and nothing is kept on the server. Only earlier check-ins made the same way count: same
name, glasses setting, language, place where blinks were measured, and not unclear. At least 3 are needed. The
baseline is the median of the earliest (up to 5) so slow change is not absorbed into it; a change must exceed both 2.5
robust standard deviations and a minimum meaningful change per measure (`METRICS`). "Worth repeating" appears when the
overall score or two measures moved the unfavourable way. These limits are not validated on patients.
Check-ins saved by older versions have no comparison data and are skipped.

## Eye signal handling and recording quality

The CRAT scoring maths is unchanged. What changed is the input that goes into it. Set `CRAT_EYE_ALGORITHM=crat` to switch every item below back to the original behaviour (default `improved`).

- **Blink detection** (`backend/services/signal_proc.py`, `ImprovedBlinkAnalyzer`): separate close (75 % of baseline) and re-open (85 %) levels, so an eye-aspect-ratio hovering at the line is one blink, not many. The baseline follows slow changes (posture, light) but stays within 25 % of the calibrated value. A gap in tracking is never counted as a blink, and the blink rate is divided by the time the face was tracked. If the face was tracked for less than 75 % of the window the result is "not enough data".
- **Whole-pixel rounding removed** (`precise_detector.py`, `face_mesh.py`): eye and iris landmarks are kept as decimals.
- **Frame timing**: the browser sends the time it captured each frame (`X-Capture-Ms`). The server uses it instead of the arrival time, and falls back to its own clock if the value is missing or unreasonable. Results include `timing.source`.
- **Gaze**: the first 0.7 s of each calibration stage is not used and the median replaces the mean. Frames with the eyelid closing are skipped (no fake movement or response). Direction and speed use a 3-frame median. A response needs 2 frames in a row, and the reaction time is the first of them. Speed is not computed across pauses longer than 0.25 s.
- **Voice recording quality** (`audio_quality.py`): clipping, level, noise, rough signal-to-noise and seconds of speech are measured on the uploaded WAV. This does not change the voice score. A poor recording makes the check-in "unclear", a fair one lowers its confidence, and the results page says what to fix.

All limits are rule-of-thumb values. They were checked on synthetic signals only, not on real webcam or patient recordings. Head-pose correction and a trained replacement for the voice model are not included: both need real labelled data.

## Blink measurement (no separate blink test)
People blink differently once they know blinking is being counted. So the check-in no longer has a blink task.
While the person does the voice task the browser also sends camera frames to the same blink analyser
(`POST /blink/start` with `{"context": "voice"}`), starting at the 3-second countdown.
- The instructions and screen text never mention blinking. The consent line on the first screen and the privacy note
  say plainly that eye and face movement, including blinking, is measured, and the last screen explains it again
  (a short debrief). The camera preview is visible during the voice task. Nothing is hidden, only not emphasised.
- The first seconds are not counted: `CRAT_BLINK_WARMUP_S` (default 5) plus the analyser's own 5 s calibration. The analyser
  needs a 44 s window afterwards, so a longer warm-up does not fit inside a 55 s task. Making it 20 to 30 s would need
  a longer voice task or a longer stage before it.
- The results say where blinks were measured (`eye.context`). Blink rate depends on the task (lower when reading, higher
  when talking), so only compare check-ins done the same way. The normal range in `core/dementia_analyzer.py` is
  for resting eyes and was not re-fitted for talking. Fit it on your own data before relying on it.
- The old stand-alone run is still in the API (and the original tests), but the web UI does not use it.
- No spoken picture-quality hints are given during the voice task, because the microphone would record them.
  The set-up check and the quality grade still apply.

## Language tasks (speech content)
The voice test only looks at *how* a person sounds. These tasks look at *what* they say. Audio is turned into text on
this computer with Whisper (`faster-whisper`; no third-party cloud), then `backend/services/language_features.py`
works out: parts of the picture or story named, repeated words, filler words and false starts, word variety (MATTR,
Brunet W, Honore R), sentence length, vague words ("thing", "stuff"), how much of it is about the picture, pauses
(from word timestamps) and speech rate. Tasks: picture 1 (the voice-test recording is reused), picture 2 (kitchen),
one minute of animal naming, and a short story retold from memory. All words and picture parts are in
`backend/data/speech_tasks.json`.

**Read this before relying on it**
- Results are shown on their own tab and are **not part of the overall score**. No model has been trained on
  confirmed patients and healthy controls, so the "checks outside the usual limits" are rule-of-thumb hints
  (limits listed in `RULES` in `language_features.py`), not validated.
- To make them mean something, collect labelled data: set `CRAT_LOG_SPEECH_FEATURES=1` (writes numbers only, no
  transcript, to `data/speech_features.csv`), add diagnosis labels, train a model per task, and save it as
  `core/models/language_model.pkl` (`{task_id: {"model": ..., "features": [...], "impute": {...}}}`). The score then
  appears as `model_score`.
- The first run downloads the Whisper model, so it needs internet once. Set `CRAT_ASR_MODEL` (default `small`).
  Whisper is much weaker in Malayalam than in English; use `medium` or `large-v3`, or a Malayalam fine-tuned model
  converted for CTranslate2, and check word error rate on real recordings of older speakers before trusting any number.
- Whisper tends to leave out "um" and "uh" and can invent words on silence. The code uses voice-activity filtering and
  drops low-confidence segments, but filler counts are still under-estimates.
- The Malayalam instructions, story, picture-part words and word lists were written without a native speaker and
  need review. Malayalam words match by their beginning because the language joins endings onto words.
- The pictures and story are original (not the Cookie Theft picture).
- If `faster-whisper` is not installed, the rest of the app works and the language step shows a notice.
- Settings: `CRAT_ASR_ENABLED`, `CRAT_ASR_MODEL`, `CRAT_ASR_DEVICE` (`cpu` or `cuda`), `CRAT_ASR_COMPUTE`,
  `CRAT_ASR_MODEL_DIR`, `CRAT_BLINK_WARMUP_S`, `CRAT_BLINK_PASSIVE_MAX_SECONDS`, `CRAT_SPEECH_MIN_SECONDS`, `CRAT_SPEECH_MAX_SECONDS`, `CRAT_LOG_SPEECH_FEATURES`.

## Config (environment variables)

`CRAT_EYE_ALGORITHM` = `improved` (default) or `crat`.
`PORT`, `HOST`, `DEBUG`, `CRAT_DATA_DIR`, `CRAT_LOG_RETRAIN_DATA` (default on: appends voice feature numbers,
no audio, to `retrain_data.csv`; set to 0 to disable), `CRAT_QUALITY_GATE`, `SESSION_TTL_SECONDS`, and the limits in `backend/config.py`.

## Tests
`python -m pytest tests -q`. These use fake face trackers and a fake speech-to-text engine; the real MediaPipe, librosa and Whisper are not exercised.

## Notes
- Eye tracking needs `mediapipe==0.10.21` on Python 3.12 (see the original SETUP.md). The Settings page shows server status.
- Camera frames are analysed one at a time and not stored. The voice and language recordings are deleted after analysis (the transcript is kept in server memory for the session only, and not in the browser's saved history).
- Changes to the original files: one line in `core/voice_dimentia.py` (also catch `OSError` when PortAudio is missing).
  On the server `save_to_excel` is disabled. The gaze fixation wait is drawn once per trial and saccade speed is
  normalised to a 640 px frame.
- Accuracy: the voice model is 63.7% accurate (75% specificity, 52.5% sensitivity). Blink and gaze scores are not validated.
  This is a screening aid, not a diagnosis.
