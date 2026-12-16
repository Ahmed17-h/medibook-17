from flask import Flask, jsonify, request
import mysql.connector
import requests
from werkzeug.security import generate_password_hash, check_password_hash
from config import BILLING_SERVICE_URL, DB_CONFIG, SERVICE_PORT, TEAM_ID

app = Flask(__name__)


def get_db_connection():
    """Create and return a MySQL connection using configured settings."""
    return mysql.connector.connect(**DB_CONFIG)


def error_response(code, message, status_code):
    """Return a unified JSON error response."""
    return jsonify({"error": {"code": code, "message": message}}), status_code


@app.errorhandler(400)
def handle_bad_request(error):
    return error_response("VALIDATION_ERROR", "Invalid JSON or request payload", 400)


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
    return jsonify({"service": "patient", "status": "UP", "team_id": TEAM_ID}), 200


@app.route('/api/patients/register', methods=['POST'])
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Valid JSON object body is required", 400)

    name = data.get('name')
    email = data.get('email')
    phone = data.get('phone')
    password = data.get('password')
    plan_code = data.get('insurance_plan_code')

    if not isinstance(name, str) or not name.strip():
        return error_response("VALIDATION_ERROR", "Name is required", 400)
    if not isinstance(email, str) or '@' not in email.strip():
        return error_response("VALIDATION_ERROR", "Invalid email format", 400)
    if not isinstance(phone, str) or not (len(phone) == 11 and phone.startswith("01") and phone.isdigit() and phone.isascii()):
        return error_response("VALIDATION_ERROR", "Phone must be 11 digits starting with 01", 400)
    if not isinstance(password, str) or len(password) < 6:
        return error_response("VALIDATION_ERROR", "Password must be at least 6 characters", 400)

    clean_name = name.strip()
    clean_email = email.strip()

    clean_plan = None
    if plan_code is not None:
        if not isinstance(plan_code, str):
            return error_response("VALIDATION_ERROR", "Invalid insurance_plan_code", 400)
        if plan_code.strip():
            clean_plan = plan_code.strip()

    if clean_plan:
        try:
            resp = requests.get(f"{BILLING_SERVICE_URL}/api/billing/plans/{clean_plan}", timeout=3)
            if resp.status_code == 404:
                return error_response("VALIDATION_ERROR", f"Insurance plan {clean_plan} not found", 400)
            if resp.status_code != 200:
                return error_response("SERVICE_UNAVAILABLE", "Billing service unavailable", 503)
        except requests.exceptions.RequestException:
            return error_response("SERVICE_UNAVAILABLE", "Billing service is down", 503)

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT patient_id FROM patients WHERE email = %s", (clean_email,))
        if cursor.fetchone():
            return error_response("EMAIL_EXISTS", "Email is already registered", 409)

        pwd_hash = generate_password_hash(password)
        cursor.execute(
            "INSERT INTO patients (name, email, phone, password_hash, insurance_plan_code) "
            "VALUES (%s, %s, %s, %s, %s)",
            (clean_name, clean_email, phone, pwd_hash, clean_plan)
        )
        conn.commit()
        patient_id = cursor.lastrowid

        cursor.execute(
            "SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits "
            "FROM patients WHERE patient_id = %s",
            (patient_id,)
        )
        patient = cursor.fetchone()
        return jsonify(patient), 201
    except mysql.connector.IntegrityError:
        if conn is not None:
            conn.rollback()
        return error_response("EMAIL_EXISTS", "Email is already registered", 409)
    except mysql.connector.Error as err:
        if conn is not None:
            conn.rollback()
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    except Exception as exc:
        if conn is not None:
            conn.rollback()
        app.logger.exception("Unexpected error: %s", exc)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


@app.route('/api/patients/login', methods=['POST'])
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Valid JSON object body is required", 400)

    email = data.get('email')
    password = data.get('password')

    if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password:
        return error_response("VALIDATION_ERROR", "Email and password are required", 400)

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT patient_id, name, password_hash FROM patients WHERE email = %s",
            (email.strip(),)
        )
        patient = cursor.fetchone()
        if not patient or not check_password_hash(patient['password_hash'], password):
            return error_response("INVALID_CREDENTIALS", "Invalid email or password", 401)
        return jsonify({"patient_id": patient['patient_id'], "name": patient['name']}), 200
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


@app.route('/api/patients/<int:patient_id>', methods=['GET'])
def get_profile(patient_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT patient_id, name, email, phone, insurance_plan_code, completed_visits "
            "FROM patients WHERE patient_id = %s",
            (patient_id,)
        )
        patient = cursor.fetchone()
        if not patient:
            return error_response("NOT_FOUND", f"Patient {patient_id} not found", 404)
        return jsonify(patient), 200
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


@app.route('/api/patients/<int:patient_id>/visits', methods=['PUT'])
def update_visits(patient_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "UPDATE patients SET completed_visits = completed_visits + 1 WHERE patient_id = %s",
            (patient_id,)
        )
        conn.commit()
        if cursor.rowcount == 0:
            return error_response("NOT_FOUND", f"Patient {patient_id} not found", 404)
        cursor.execute(
            "SELECT completed_visits FROM patients WHERE patient_id = %s",
            (patient_id,)
        )
        patient = cursor.fetchone()
        return jsonify({
            "patient_id": patient_id,
            "completed_visits": patient["completed_visits"],
            "message": "Visits incremented successfully"
        }), 200
    except mysql.connector.Error as err:
        if conn is not None:
            conn.rollback()
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    except Exception as exc:
        if conn is not None:
            conn.rollback()
        app.logger.exception("Unexpected error: %s", exc)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=SERVICE_PORT, debug=False)
