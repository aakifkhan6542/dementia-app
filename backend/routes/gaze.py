from flask import jsonify

from backend.controllers import gaze_controller as c


def register(api):
    @api.post("/sessions/<session_id>/gaze/start")
    def gaze_start():
        return jsonify(c.start())

    @api.post("/sessions/<session_id>/gaze/frame")
    def gaze_frame():
        return jsonify(c.frame())

    @api.post("/sessions/<session_id>/gaze/stop")
    def gaze_stop():
        return jsonify(c.stop())

    @api.get("/sessions/<session_id>/gaze")
    def gaze_get():
        return jsonify(c.get())
