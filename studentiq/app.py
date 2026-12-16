from __future__ import annotations

import logging
import os
import threading

from flask import Flask, Response, jsonify, render_template, request

from chatbot import (
    ChatGenerationError,
    ChatUnavailableError,
    StudentChatbotService,
)


logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("studentiq.app")
_service_lock = threading.Lock()


def create_app(service: StudentChatbotService | None = None) -> Flask:
    app = Flask(__name__)
    app.config["CHATBOT_SERVICE"] = service
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

    def get_service() -> StudentChatbotService:
        current = app.config.get("CHATBOT_SERVICE")
        if current is None:
            with _service_lock:
                current = app.config.get("CHATBOT_SERVICE")
                if current is None:
                    current = StudentChatbotService()
                    app.config["CHATBOT_SERVICE"] = current
        return current

    app.extensions["studentiq_service_getter"] = get_service

    @app.get("/")
    def dashboard_page():
        return render_template("dashboard.html", page="dashboard")

    @app.get("/chat")
    def chatbot_page():
        return render_template("chatbot.html", page="chat")

    @app.get("/students")
    def students_page():
        return render_template("students.html", page="students")

    @app.get("/analytics")
    def analytics_page():
        return render_template("analytics.html", page="analytics")

    @app.get("/reports")
    def reports_page():
        return render_template("reports.html", page="reports")

    @app.get("/about")
    def about_page():
        return render_template("about.html", page="about")

    @app.get("/api/dashboard")
    def dashboard_data():
        try:
            return jsonify(get_service().dashboard())
        except Exception:
            logger.exception("Dashboard data could not be generated")
            return jsonify(error="Dashboard data is temporarily unavailable."), 500

    @app.get("/api/students")
    def students_data():
        class_name = request.args.get("class")
        if class_name not in (None, "Class A", "Class B"):
            return jsonify(error="Class must be 'Class A' or 'Class B'."), 400
        try:
            return jsonify(get_service().students(class_name))
        except Exception:
            logger.exception("Student records could not be loaded")
            return jsonify(error="Student records are temporarily unavailable."), 500

    @app.get("/api/analytics")
    def analytics_data():
        try:
            return jsonify(get_service().analytics())
        except Exception:
            logger.exception("Analytics could not be generated")
            return jsonify(error="Analytics are temporarily unavailable."), 500

    @app.post("/api/chat")
    def chat():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="Send a JSON object containing a question."), 400
        question = payload.get("question")
        if not isinstance(question, str) or not question.strip():
            return jsonify(error="Please enter a question."), 400
        try:
            return jsonify(answer=get_service().answer(question.strip()))
        except ChatUnavailableError as error:
            return jsonify(error=str(error), code="chat_unavailable"), 503
        except ChatGenerationError as error:
            return jsonify(error=str(error), code="generation_failed"), 502
        except Exception:
            logger.exception("Chat request failed unexpectedly")
            return jsonify(error="The chatbot could not process that question."), 500

    @app.get("/api/health")
    def health():
        try:
            return jsonify(get_service().health())
        except Exception:
            logger.exception("Health status could not be checked")
            return jsonify(error="Service status is temporarily unavailable."), 500

    @app.post("/api/clear-chat")
    def clear_chat():
        return jsonify(cleared=True)

    @app.get("/api/reports.csv")
    def report_csv():
        try:
            content = get_service().report_csv()
            return Response(
                content,
                mimetype="text/csv",
                headers={
                    "Content-Disposition": 'attachment; filename="studentiq-report.csv"'
                },
            )
        except Exception:
            logger.exception("CSV report could not be created")
            return jsonify(error="The report could not be generated."), 500

    @app.errorhandler(404)
    def not_found(_error):
        if request.path.startswith("/api/"):
            return jsonify(error="API endpoint not found."), 404
        return render_template("about.html", page="about"), 404

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.getenv("FLASK_HOST", "127.0.0.1"),
        port=int(os.getenv("FLASK_PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
