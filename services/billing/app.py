from decimal import Decimal, ROUND_HALF_UP

import mysql.connector
import requests
from flask import Flask, jsonify, request

from config import (
    BOOKING_FEE,
    DB_CONFIG,
    DOCTOR_SERVICE_URL,
    LOYALTY_DISCOUNT_PERCENT,
    LOYALTY_THRESHOLD,
    PATIENT_SERVICE_URL,
    REQUEST_TIMEOUT,
    SERVICE_PORT,
    TEAM_ID,
)

app = Flask(__name__)

ER_DUP_ENTRY = 1062


class ServiceUnavailable(Exception):
    """Another service is down, timed out, or sent back something unreadable."""


class ResourceNotFound(Exception):
    """A doctor or patient needed for the price calculation does not exist."""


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


def is_positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def money(value):
    """Round a Decimal to 2 decimals (EGP)."""
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validate_ids(data, fields):
    """Return an error response if the body is not an object with positive integer ids, else None."""
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Valid JSON object body is required", 400)
    for field in fields:
        if not is_positive_int(data.get(field)):
            return error_response("VALIDATION_ERROR", f"{field} must be a positive integer", 400)
    return None


def calculate_price(patient_id, doctor_id):
    """Price breakdown shared by quote and invoices.

    Billing calls the Doctor service (fee) and the Patient service (plan and completed
    visits), then reads the plan from its own insurance_plans table."""
    status, doctor = call_service("Doctor", "GET", f"{DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}")
    if status == 404:
        raise ResourceNotFound(f"Doctor {doctor_id} not found")
    if status != 200:
        raise ServiceUnavailable("Doctor service returned an unexpected reply")

    status, patient = call_service("Patient", "GET", f"{PATIENT_SERVICE_URL}/api/patients/{patient_id}")
    if status == 404:
        raise ResourceNotFound(f"Patient {patient_id} not found")
    if status != 200:
        raise ServiceUnavailable("Patient service returned an unexpected reply")

    # 1. fee
    fee = money(Decimal(str(doctor["consultation_fee"])))

    # 2. loyalty discount: 10% once the patient reached the team threshold (T = 17 -> 5 visits)
    completed_visits = int(patient.get("completed_visits") or 0)
    if completed_visits >= LOYALTY_THRESHOLD:
        loyalty_discount = money(fee * Decimal(LOYALTY_DISCOUNT_PERCENT) / Decimal(100))
    else:
        loyalty_discount = money(0)

    # 3. price after the loyalty discount
    after_discount = fee - loyalty_discount

    # 4. insurance: coverage_percent of after_discount, capped by max_coverage (0 without a plan)
    insurance_covered = money(0)
    plan_code = patient.get("insurance_plan_code")
    plan_used = None
    if plan_code:
        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT plan_code, coverage_percent, max_coverage "
                "FROM insurance_plans WHERE plan_code = %s",
                (plan_code,)
            )
            plan = cursor.fetchone()
        finally:
            if cursor is not None:
                cursor.close()
            if conn is not None:
                conn.close()
        if plan:
            plan_used = plan["plan_code"]
            covered = money(after_discount * Decimal(plan["coverage_percent"]) / Decimal(100))
            insurance_covered = min(covered, money(Decimal(plan["max_coverage"])))

    # 5. booking fee (never covered by insurance) and 6. total
    booking_fee = money(Decimal(BOOKING_FEE))
    total = after_discount - insurance_covered + booking_fee

    return {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "consultation_fee": fee,
        "loyalty_discount": loyalty_discount,
        "insurance_plan": plan_used,
        "insurance_covered": insurance_covered,
        "booking_fee": booking_fee,
        "total": total,
    }


def serialize_quote(breakdown):
    return {
        "patient_id": breakdown["patient_id"],
        "doctor_id": breakdown["doctor_id"],
        "consultation_fee": float(breakdown["consultation_fee"]),
        "loyalty_discount": float(breakdown["loyalty_discount"]),
        "insurance_plan": breakdown["insurance_plan"],
        "insurance_covered": float(breakdown["insurance_covered"]),
        "booking_fee": float(breakdown["booking_fee"]),
        "total": float(breakdown["total"]),
    }


def serialize_invoice(row):
    created_at = row.get("created_at")
    return {
        "invoice_id": row["invoice_id"],
        "appointment_id": row["appointment_id"],
        "patient_id": row["patient_id"],
        "consultation_fee": float(row["consultation_fee"]),
        "loyalty_discount": float(row["loyalty_discount"]),
        "insurance_covered": float(row["insurance_covered"]),
        "booking_fee": float(row["booking_fee"]),
        "total": float(row["total"]),
        "status": row["status"],
        "created_at": created_at.isoformat(sep=" ", timespec="seconds") if created_at else None,
    }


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


@app.route('/api/billing/quote', methods=['POST'])
def quote():
    """Price breakdown for a patient and a doctor. Saves nothing."""
    data = request.get_json(silent=True)
    invalid = validate_ids(data, ("patient_id", "doctor_id"))
    if invalid:
        return invalid
    try:
        breakdown = calculate_price(data["patient_id"], data["doctor_id"])
        return jsonify(serialize_quote(breakdown)), 200
    except ResourceNotFound as exc:
        return error_response("NOT_FOUND", str(exc), 404)
    except ServiceUnavailable as exc:
        return error_response("SERVICE_UNAVAILABLE", str(exc), 503)
    except mysql.connector.Error as err:
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    except Exception as exc:
        app.logger.exception("Unexpected error: %s", exc)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)


@app.route('/api/billing/invoices', methods=['POST'])
def create_invoice():
    """Same calculation as quote, saved as an invoice (one invoice per appointment)."""
    data = request.get_json(silent=True)
    invalid = validate_ids(data, ("appointment_id", "patient_id", "doctor_id"))
    if invalid:
        return invalid

    appointment_id = data["appointment_id"]
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT invoice_id FROM invoices WHERE appointment_id = %s", (appointment_id,))
        if cursor.fetchone():
            return error_response(
                "INVOICE_EXISTS", f"Appointment {appointment_id} already has an invoice", 409
            )

        breakdown = calculate_price(data["patient_id"], data["doctor_id"])

        cursor.execute(
            "INSERT INTO invoices (appointment_id, patient_id, consultation_fee, loyalty_discount, "
            "insurance_covered, booking_fee, total) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                appointment_id,
                breakdown["patient_id"],
                breakdown["consultation_fee"],
                breakdown["loyalty_discount"],
                breakdown["insurance_covered"],
                breakdown["booking_fee"],
                breakdown["total"],
            )
        )
        conn.commit()

        cursor.execute(
            "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, "
            "insurance_covered, booking_fee, total, status, created_at "
            "FROM invoices WHERE invoice_id = %s",
            (cursor.lastrowid,)
        )
        return jsonify(serialize_invoice(cursor.fetchone())), 201
    except ResourceNotFound as exc:
        return error_response("NOT_FOUND", str(exc), 404)
    except ServiceUnavailable as exc:
        return error_response("SERVICE_UNAVAILABLE", str(exc), 503)
    except mysql.connector.IntegrityError as err:
        # Two requests for the same appointment at the same moment: the UNIQUE key wins.
        if conn is not None:
            conn.rollback()
        if err.errno == ER_DUP_ENTRY:
            return error_response(
                "INVOICE_EXISTS", f"Appointment {appointment_id} already has an invoice", 409
            )
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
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


@app.route('/api/billing/invoices/<int:appointment_id>', methods=['GET'])
def get_invoice(appointment_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, "
            "insurance_covered, booking_fee, total, status, created_at "
            "FROM invoices WHERE appointment_id = %s",
            (appointment_id,)
        )
        invoice = cursor.fetchone()
        if not invoice:
            return error_response("NOT_FOUND", f"Invoice for appointment {appointment_id} not found", 404)
        return jsonify(serialize_invoice(invoice)), 200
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


@app.route('/api/billing/invoices/<int:appointment_id>/cancel', methods=['PUT'])
def cancel_invoice(appointment_id):
    """Cancel an issued invoice without changing any other service's state."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, "
            "insurance_covered, booking_fee, total, status, created_at "
            "FROM invoices WHERE appointment_id = %s",
            (appointment_id,)
        )
        invoice = cursor.fetchone()
        if not invoice:
            return error_response("NOT_FOUND", f"Invoice for appointment {appointment_id} not found", 404)
        if invoice["status"] != "ISSUED":
            return error_response("INVALID_STATUS", "Only issued invoices can be cancelled", 409)
        cursor.execute(
            "UPDATE invoices SET status = 'CANCELLED' WHERE appointment_id = %s AND status = 'ISSUED'",
            (appointment_id,)
        )
        if cursor.rowcount == 0:
            return error_response("INVALID_STATUS", "Only issued invoices can be cancelled", 409)
        conn.commit()
        cursor.execute(
            "SELECT invoice_id, appointment_id, patient_id, consultation_fee, loyalty_discount, "
            "insurance_covered, booking_fee, total, status, created_at "
            "FROM invoices WHERE appointment_id = %s",
            (appointment_id,)
        )
        return jsonify(serialize_invoice(cursor.fetchone())), 200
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
