from flask import jsonify

from backend.controllers import results_controller as c


def register(api):
    @api.get("/sessions/<session_id>/results")
    def results():
        return jsonify(c.get())
