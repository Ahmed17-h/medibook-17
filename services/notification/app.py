import mysql.connector
import requests
from flask import Flask, jsonify, request

from config import (
    APPOINTMENT_SERVICE_URL,
    BILLING_SERVICE_URL,
    CLINIC_NAME,
    DB_CONFIG,
    DOCTOR_SERVICE_URL,
    PATIENT_SERVICE_URL,
    REQUEST_TIMEOUT,
    SERVICE_PORT,
    TEAM_ID,
)

app = Flask(__name__)

VALID_TYPES = {'CONFIRMED', 'CANCELLED', 'COMPLETED', 'RESCHEDULED'}


class ServiceUnavailable(Exception):
    """Another service is down, timed out, or sent back something unreadable."""


class ResourceNotFound(Exception):
    """Something this message needs (appointment, patient, doctor, slot, invoice) does not exist."""


def get_db_connection():
    """Create and return a MySQL connection using configured settings."""
    return mysql.connector.connect(**DB_CONFIG)


def error_response(code, message, status_code):
    """Return a unified JSON error response."""
    return jsonify({"error": {"code": code, "message": message}}), status_code


def call_service(service_name, method, url, **kwargs):
    """Call another service with timeout=3. Returns (status_code, json_body).
    Down, timeout, bad JSON or a 5xx reply -> ServiceUnavailable (becomes 503)."""
    try:
        response = requests.request(method, url, timeout=REQUEST_TIMEOUT, **kwargs)
    except requests.exceptions.RequestException:
        raise ServiceUnavailable(f"{service_name} service is unavailable")
    if response.status_code >= 500:
        raise ServiceUnavailable(f"{service_name} service is unavailable")
    try:
        return response.status_code, response.json()
    except ValueError:
        raise ServiceUnavailable(f"{service_name} service returned an invalid response")


def fetch(service_name, url, what):
    """GET from another service: 200 -> JSON, 404 -> ResourceNotFound, anything else -> 503."""
    status, body = call_service(service_name, "GET", url)
    if status == 404:
        raise ResourceNotFound(f"{what} not found")
    if status != 200:
        raise ServiceUnavailable(f"{service_name} service returned an unexpected reply")
    return body


def is_positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def build_messages(notification_type, ctx):
    """Return (subject, email_body, sms_text) for one notification type."""
    number = ctx["appointment_id"]
    when = f"{ctx['slot_date']} at {ctx['start_time']}"
    sms_when = f"{ctx['slot_date']} {ctx['start_time']}"
    first_name = ctx["first_name"]
    doctor = ctx["doctor_name"]
    room = ctx["room"]

    if notification_type == "CONFIRMED":
        amount = f"{ctx['total']:.2f} EGP"
        return (
            f"[{CLINIC_NAME}] Appointment #{number} confirmed",
            f"Dear {first_name}, your appointment with {doctor} is on {when}, room {room}. "
            f"Amount due: {amount}.",
            f"{CLINIC_NAME}: Appt #{number} confirmed {sms_when}. Pay {amount}.",
        )
    if notification_type == "CANCELLED":
        return (
            f"[{CLINIC_NAME}] Appointment #{number} cancelled",
            f"Dear {first_name}, your appointment with {doctor} on {when} has been cancelled.",
            f"{CLINIC_NAME}: Appt #{number} cancelled {sms_when}.",
        )
    if notification_type == "COMPLETED":
        return (
            f"[{CLINIC_NAME}] Appointment #{number} completed",
            f"Dear {first_name}, your visit with {doctor} on {ctx['slot_date']} is completed. "
            f"Thank you for choosing {CLINIC_NAME}.",
            f"{CLINIC_NAME}: Appt #{number} completed. Thank you!",
        )
    # RESCHEDULED
    return (
        f"[{CLINIC_NAME}] Appointment #{number} rescheduled",
        f"Dear {first_name}, your appointment with {doctor} has been moved to {when}, room {room}.",
        f"{CLINIC_NAME}: Appt #{number} rescheduled to {sms_when}.",
    )


def serialize_log(row):
    sent_at = row["sent_at"]
    return {
        "notification_id": row["notification_id"],
        "appointment_id": row["appointment_id"],
        "patient_id": row["patient_id"],
        "channel": row["channel"],
        "type": row["type"],
        "message": row["message"],
        "sent_at": sent_at.isoformat(sep=" ", timespec="seconds") if sent_at else None,
    }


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
    return jsonify({"service": "notification", "status": "UP", "team_id": TEAM_ID}), 200


@app.route('/api/notifications/send', methods=['POST'])
def send_notification():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Valid JSON object body is required", 400)

    appointment_id = data.get("appointment_id")
    notification_type = data.get("type")
    if not is_positive_int(appointment_id):
        return error_response("VALIDATION_ERROR", "appointment_id must be a positive integer", 400)
    if not isinstance(notification_type, str) or notification_type not in VALID_TYPES:
        return error_response(
            "VALIDATION_ERROR", "type must be one of CONFIRMED, CANCELLED, COMPLETED, RESCHEDULED", 400
        )

    conn = None
    cursor = None
    try:
        # 1. the appointment: who, which doctor, which slot
        appointment = fetch(
            "Appointment", f"{APPOINTMENT_SERVICE_URL}/api/appointments/{appointment_id}",
            f"Appointment {appointment_id}"
        )
        # 2. the patient: name, email, phone
        patient = fetch(
            "Patient", f"{PATIENT_SERVICE_URL}/api/patients/{appointment['patient_id']}",
            f"Patient {appointment['patient_id']}"
        )
        # 3. Doctor & Schedule twice: doctor name and room, then slot date and time
        doctor = fetch(
            "Doctor", f"{DOCTOR_SERVICE_URL}/api/doctors/{appointment['doctor_id']}",
            f"Doctor {appointment['doctor_id']}"
        )
        slot = fetch(
            "Doctor", f"{DOCTOR_SERVICE_URL}/api/slots/{appointment['slot_id']}",
            f"Slot {appointment['slot_id']}"
        )
        # 4. CONFIRMED only: the invoice total from Billing
        total = None
        if notification_type == "CONFIRMED":
            invoice = fetch(
                "Billing", f"{BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}",
                f"Invoice for appointment {appointment_id}"
            )
            total = float(invoice["total"])
    except ResourceNotFound as exc:
        return error_response("NOT_FOUND", str(exc), 404)
    except ServiceUnavailable as exc:
        return error_response("SERVICE_UNAVAILABLE", str(exc), 503)
    except Exception as exc:
        app.logger.exception("Unexpected error: %s", exc)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)

    full_name = (patient.get("name") or "").strip()
    subject, email_body, sms_text = build_messages(notification_type, {
        "appointment_id": appointment_id,
        "first_name": full_name.split()[0] if full_name else "Patient",
        "doctor_name": doctor["name"],
        "room": doctor["room"],
        "slot_date": slot["slot_date"],
        "start_time": slot["start_time"],
        "total": total,
    })

    # 5. save 2 rows (one EMAIL, one SMS) in a single transaction, then print both messages
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        insert_sql = (
            "INSERT INTO notification_log (appointment_id, patient_id, channel, type, message) "
            "VALUES (%s, %s, %s, %s, %s)"
        )
        cursor.execute(
            insert_sql,
            (appointment_id, appointment["patient_id"], "EMAIL", notification_type,
             f"Subject: {subject}\n{email_body}")
        )
        cursor.execute(
            insert_sql,
            (appointment_id, appointment["patient_id"], "SMS", notification_type, sms_text)
        )
        conn.commit()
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

    print(f"EMAIL TO: {patient['email']}\nSubject: {subject}\nBody: {email_body}", flush=True)
    print(f"SMS TO: {patient['phone']} | {sms_text}\n", flush=True)
    return jsonify({"logged": 2}), 201


@app.route('/api/notifications', methods=['GET'])
def list_notifications():
    """A patient's logged messages, newest first."""
    raw_patient_id = request.args.get("patient_id")
    if raw_patient_id is None or not raw_patient_id.strip():
        return error_response("VALIDATION_ERROR", "patient_id query parameter is required", 400)
    try:
        patient_id = int(raw_patient_id)
    except ValueError:
        return error_response("VALIDATION_ERROR", "patient_id must be a positive integer", 400)
    if patient_id <= 0:
        return error_response("VALIDATION_ERROR", "patient_id must be a positive integer", 400)

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT notification_id, appointment_id, patient_id, channel, type, message, sent_at "
            "FROM notification_log WHERE patient_id = %s "
            "ORDER BY sent_at DESC, notification_id DESC",
            (patient_id,)
        )
        return jsonify([serialize_log(row) for row in cursor.fetchall()]), 200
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
