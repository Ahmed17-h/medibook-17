from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

import config
from utils import ApiError, error_response, get_db, call_service  # noqa: F401

app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify({"service": config.SERVICE_NAME, "status": "UP"})


# ---------------- TODO: your endpoints go here ----------------


# ---------------- Global error handlers (one error format) ----------------
@app.errorhandler(ApiError)
def handle_api_error(e):
    return error_response(e.status, e.code, e.message)


@app.errorhandler(HTTPException)
def handle_http_error(e):
    code = {400: "VALIDATION_ERROR", 404: "NOT_FOUND"}.get(e.code, "ERROR")
    return error_response(e.code, code, e.description)


@app.errorhandler(Exception)
def handle_unexpected(e):
    app.logger.exception(e)
    return error_response(500, "INTERNAL_ERROR", "Unexpected server error")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT, debug=True)
