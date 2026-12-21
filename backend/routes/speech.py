from flask import jsonify

from backend.controllers import speech_controller as c


def register(api):
    @api.get("/speech/tasks")
    def speech_tasks():
        return jsonify(c.tasks())

    @api.post("/sessions/<session_id>/speech/<task_id>")
    def speech_submit(task_id):
        return jsonify(c.submit(task_id)), 202

    @api.get("/sessions/<session_id>/speech/<task_id>")
    def speech_status(task_id):
        return jsonify(c.status(task_id))

    @api.get("/sessions/<session_id>/speech")
    def speech_status_all():
        return jsonify(c.status_all())
