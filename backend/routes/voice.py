from flask import jsonify

from backend.controllers import voice_controller as c


def register(api):
    @api.post("/sessions/<session_id>/voice")
    def voice_submit():
        body, status = c.submit()
        return jsonify(body), status

    @api.get("/sessions/<session_id>/voice")
    def voice_status():
        return jsonify(c.status())
