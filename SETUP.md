# Setup

1. Install **Python 3.12** (the legacy MediaPipe `solutions` API used by the CRAT code is in `mediapipe==0.10.21`).
   Python 3.11 is likely to work too but has not been tested here.
2. In this folder:
   ```
   python3.12 -m venv .venv
   .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   python server.py
   ```
3. Open http://localhost:5000 (use `localhost`; camera and microphone are blocked on other addresses).
4. Open **Settings** in the app. It shows whether MediaPipe, librosa and the speech engine are ready.

If the page says "This MediaPipe build has no 'solutions' API", a newer mediapipe is installed:
`pip install mediapipe==0.10.21`.

Where data lives: a check-in is held in server memory for 30 minutes of inactivity. The history, settings and
reports stay in the browser (localStorage) on that computer only. The server writes only `data/retrain_data.csv`
(voice feature numbers, no audio or names) and removes recordings after analysis. Clearing browser data deletes the history.
