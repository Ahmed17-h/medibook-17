from flask import Flask, jsonify
import mysql.connector
from config import DB_CONFIG, SERVICE_PORT, TEAM_ID

app = Flask(__name__)


def get_db_connection():
    """Create and return a MySQL connection using configured settings."""
    return mysql.connector.connect(**DB_CONFIG)


def error_response(code, message, status_code):
    """Return a unified JSON error response."""
    return jsonify({"error": {"code": code, "message": message}}), status_code


@app.errorhandler(400)
def handle_bad_request(error):
    return error_response("VALIDATION_ERROR", "Invalid request", 400)


@app.errorhandler(404)
def handle_not_found(error):
    return error_response("NOT_FOUND", "Endpoint not found", 404)


@app.errorhandler(405)
def handle_method_not_allowed(error):
    return error_response("METHOD_NOT_ALLOWED", "Method not allowed", 405)


@app.errorhandler(500)
def handle_internal_error(error):
    return error_response("INTERNAL_ERROR", "Internal server error", 500)


@app.route('/health', methods=['GET'])
def health():
    return jsonify({"service": "billing", "status": "UP", "team_id": TEAM_ID}), 200


@app.route('/api/billing/plans/<plan_code>', methods=['GET'])
def get_plan(plan_code):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT plan_code, plan_name, coverage_percent, max_coverage "
            "FROM insurance_plans WHERE plan_code = %s",
            (plan_code,)
        )
        plan = cursor.fetchone()
        if not plan:
            return error_response("NOT_FOUND", f"Insurance plan {plan_code} not found", 404)
        plan['coverage_percent'] = float(plan['coverage_percent'])
        plan['max_coverage'] = float(plan['max_coverage'])
        return jsonify(plan), 200
    except mysql.connector.Error as err:
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    except Exception as exc:
        app.logger.exception("Unexpected error: %s", exc)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=SERVICE_PORT, debug=False)
