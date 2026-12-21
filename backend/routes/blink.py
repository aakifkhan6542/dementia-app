from flask import jsonify

from backend.controllers import blink_controller as c


def register(api):
    @api.post("/sessions/<session_id>/blink/start")
    def blink_start():
        return jsonify(c.start())

    @api.post("/sessions/<session_id>/blink/frame")
    def blink_frame():
        return jsonify(c.frame())

    @api.post("/sessions/<session_id>/blink/stop")
    def blink_stop():
        return jsonify(c.stop())

    @api.get("/sessions/<session_id>/blink")
    def blink_get():
        return jsonify(c.get())
