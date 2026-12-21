from flask import jsonify

from backend.controllers import quality_controller as c


def register(api):
    @api.post("/sessions/<session_id>/quality")
    def quality_check():
        return jsonify(c.check())
