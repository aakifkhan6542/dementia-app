from flask import jsonify

from backend.controllers import trends_controller as c


def register(api):
    @api.post("/trends")
    def trends():
        return jsonify(c.compare())
