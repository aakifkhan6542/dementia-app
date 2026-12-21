from flask import jsonify

from backend.controllers import session_controller as c


def register(api):
    @api.post("/sessions")
    def create_session():
        body, status = c.create()
        return jsonify(body), status

    @api.get("/sessions/<session_id>")
    def get_session():
        return jsonify(c.get())

    @api.delete("/sessions/<session_id>")
    def delete_session():
        return jsonify(c.delete())
