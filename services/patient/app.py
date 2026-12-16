from flask import Flask, jsonify, request
import mysql.connector
import requests
from werkzeug.security import generate_password_hash, check_password_hash
from config import APPOINTMENT_SERVICE_URL, BILLING_SERVICE_URL, DB_CONFIG, REQUEST_TIMEOUT, SERVICE_PORT, TEAM_ID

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
            resp = requests.get(f"{BILLING_SERVICE_URL}/api/billing/plans/{clean_plan}", timeout=REQUEST_TIMEOUT)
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
    """Increment completed_visits, at most once per appointment.

    The optional body field `appointment_id` is an idempotency key. The key row and the
    counter update are written in the same transaction, so a client retry after a
    timeout (or a repeated complete) cannot count the same visit twice. Requests without
    the key keep the original single-increment behaviour.
    """
    data = request.get_json(silent=True)
    appointment_id = None
    if data is not None:
        if not isinstance(data, dict):
            return error_response("VALIDATION_ERROR", "Valid JSON object body is required", 400)
        raw_appointment_id = data.get("appointment_id")
        if raw_appointment_id is not None:
            if (isinstance(raw_appointment_id, bool) or not isinstance(raw_appointment_id, int)
                    or raw_appointment_id <= 0):
                return error_response("VALIDATION_ERROR", "appointment_id must be a positive integer", 400)
            appointment_id = raw_appointment_id

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT patient_id FROM patients WHERE patient_id = %s", (patient_id,))
        if not cursor.fetchone():
            return error_response("NOT_FOUND", f"Patient {patient_id} not found", 404)

        counted = True
        if appointment_id is not None:
            # One atomic statement: 1 row means the key was new, 0 means this visit was
            # already counted, so the counter below is left untouched.
            cursor.execute(
                "INSERT INTO visit_log (appointment_id, patient_id) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE appointment_id = appointment_id",
                (appointment_id, patient_id)
            )
            counted = cursor.rowcount == 1
            if not counted:
                cursor.execute(
                    "SELECT patient_id FROM visit_log WHERE appointment_id = %s",
                    (appointment_id,)
                )
                existing = cursor.fetchone()
                if existing and existing["patient_id"] != patient_id:
                    conn.rollback()
                    return error_response(
                        "VALIDATION_ERROR",
                        f"Appointment {appointment_id} is already counted for another patient",
                        409
                    )

        if counted:
            cursor.execute(
                "UPDATE patients SET completed_visits = completed_visits + 1 WHERE patient_id = %s",
                (patient_id,)
            )
        conn.commit()

        cursor.execute(
            "SELECT completed_visits FROM patients WHERE patient_id = %s",
            (patient_id,)
        )
        patient = cursor.fetchone()
        return jsonify({
            "patient_id": patient_id,
            "completed_visits": patient["completed_visits"],
            "message": "Visits incremented successfully" if counted
                       else "Visit already counted for this appointment",
            "appointment_id": appointment_id,
            "counted": counted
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


@app.route('/api/patients/<int:patient_id>/appointments', methods=['GET'])
def patient_appointments(patient_id):
    """Return the local safe profile plus appointments fetched from their owner."""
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
    except mysql.connector.Error as err:
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()

    try:
        response = requests.get(
            f"{APPOINTMENT_SERVICE_URL}/api/appointments",
            params={"patient_id": patient_id}, timeout=REQUEST_TIMEOUT
        )
    except requests.exceptions.RequestException:
        return error_response("SERVICE_UNAVAILABLE", "Appointment service is unavailable", 503)
    if response.status_code >= 500:
        return error_response("SERVICE_UNAVAILABLE", "Appointment service is unavailable", 503)
    try:
        appointments = response.json()
    except ValueError:
        return error_response("SERVICE_UNAVAILABLE", "Appointment service returned an invalid response", 503)
    if response.status_code != 200 or not isinstance(appointments, list):
        return error_response("SERVICE_UNAVAILABLE", "Appointment service returned an unexpected response", 503)
    return jsonify({"patient": patient, "appointments": appointments}), 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=SERVICE_PORT, debug=False)
