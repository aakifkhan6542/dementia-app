from flask import jsonify

from backend.controllers import health_controller


def register(api):
    @api.get("/health")
    def health():
        return jsonify(health_controller.health())
