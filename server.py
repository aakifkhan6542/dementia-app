"""Single entry point.  python server.py  ->  http://localhost:5000"""
import logging
import sys

from backend import create_app
from backend.config import Config

app = create_app(Config)


def main():
    log = logging.getLogger("crat")
    health = app.test_client().get("/api/health").get_json()
    mp = health["capabilities"]["mediapipe"]
    if not mp.get("solutions_api"):
        log.warning("MediaPipe check failed: %s", mp.get("detail") or "mediapipe not importable")
        log.warning("Blink and gaze tests will return an error until this is fixed (see SETUP.md).")
    if not health["capabilities"]["librosa"]["installed"]:
        log.warning("librosa is not installed: the voice test will fail until you run pip install -r requirements.txt")
    log.info("Loading the voice model ...")
    if app.extensions["crat"].voice.warm_up():
        log.info("Voice model ready.")
    print(f"\n  Dementia App is running:  http://localhost:{Config.PORT}\n"
          "  (Use localhost, not an IP address: browsers only allow camera/microphone on localhost or HTTPS.)\n")
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG, threaded=True, use_reloader=False)


if __name__ == "__main__":
    sys.exit(main())
