import mysql.connector
import requests
from datetime import datetime
from flask import Flask, jsonify, request

from config import (
    BILLING_SERVICE_URL,
    DB_CONFIG,
    DOCTOR_SERVICE_URL,
    NOTIFICATION_SERVICE_URL,
    PATIENT_SERVICE_URL,
    REQUEST_TIMEOUT,
    SERVICE_PORT,
    TEAM_ID,
)

app = Flask(__name__)

MAX_REASON_LENGTH = 255


class ServiceUnavailable(Exception):
    """Another service is down, timed out, or sent back something unreadable."""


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


def format_timestamp(value):
    return value.isoformat(sep=" ", timespec="seconds") if value else None


def serialize_appointment(row):
    return {
        "appointment_id": row["appointment_id"],
        "patient_id": row["patient_id"],
        "doctor_id": row["doctor_id"],
        "slot_id": row["slot_id"],
        "reason": row["reason"],
        "status": row["status"],
        "created_at": format_timestamp(row["created_at"]),
        "updated_at": format_timestamp(row["updated_at"]),
    }


def release_slot_quietly(slot_id):
    """Compensation helper: give the slot back. Never raises (a failure is only logged)."""
    try:
        status, _ = call_service("Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}/release")
        if status != 200:
            app.logger.error("Compensation: release of slot %s returned HTTP %s", slot_id, status)
    except ServiceUnavailable:
        app.logger.error("Compensation: could not release slot %s (Doctor service unavailable)", slot_id)


def reserve_slot_quietly(slot_id):
    """Compensation helper: take the slot back. Never raises (a failure is only logged)."""
    try:
        status, _ = call_service("Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}/reserve")
        if status != 200:
            app.logger.error("Compensation: reserve of slot %s returned HTTP %s", slot_id, status)
    except ServiceUnavailable:
        app.logger.error("Compensation: could not reserve slot %s (Doctor service unavailable)", slot_id)


def claim_cancellation(appointment_id):
    """Atomically move one appointment from CONFIRMED to CANCELLED (section 6.2, step 2).

    Returns True only for the request that actually performed the transition, so two
    concurrent cancels cannot both release the slot and cancel the invoice.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s AND status = %s",
            ("CANCELLED", appointment_id, "CONFIRMED")
        )
        conn.commit()
        return cursor.rowcount == 1
    finally:
        cursor.close()
        conn.close()


def restore_confirmed_after_cancel_quietly(appointment_id):
    """Compensation for cancel: undo a CANCELLED claim whose later steps failed.

    The WHERE clause only matches a row this request claimed (still CANCELLED), so it can
    never bring back an appointment that was completed by someone else. Never raises: the
    caller still returns the original error.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s AND status = %s",
            ("CONFIRMED", appointment_id, "CANCELLED")
        )
        conn.commit()
        if cursor.rowcount != 1:
            app.logger.error(
                "Compensation: appointment %s was not restored to CONFIRMED", appointment_id
            )
    except mysql.connector.Error as err:
        app.logger.error("Compensation: could not restore appointment %s: %s", appointment_id, err)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def set_status_quietly(appointment_id, new_status):
    """Compensation helper: change the status of our own appointment. Never raises."""
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s",
            (new_status, appointment_id)
        )
        conn.commit()
    except mysql.connector.Error as err:
        app.logger.error("Compensation: could not set appointment %s to %s: %s", appointment_id, new_status, err)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def claim_for_completion(appointment_id):
    """Atomically move one appointment from CONFIRMED to COMPLETED.

    Returns True only for the request that actually performed the transition, so two
    concurrent complete calls cannot both count a visit for the same appointment.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s AND status = %s",
            ("COMPLETED", appointment_id, "CONFIRMED")
        )
        conn.commit()
        return cursor.rowcount == 1
    finally:
        cursor.close()
        conn.close()


def restore_confirmed_quietly(appointment_id):
    """Compensation for complete: undo a COMPLETED claim whose visit was not recorded.

    The WHERE clause only matches a row this request claimed (still COMPLETED), so it can
    never bring back an appointment that was cancelled or completed by someone else.
    Never raises: the caller still returns the original error.
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE appointments SET status = %s WHERE appointment_id = %s AND status = %s",
            ("CONFIRMED", appointment_id, "COMPLETED")
        )
        conn.commit()
        if cursor.rowcount != 1:
            app.logger.error(
                "Compensation: appointment %s was not restored to CONFIRMED", appointment_id
            )
    except mysql.connector.Error as err:
        app.logger.error("Compensation: could not restore appointment %s: %s", appointment_id, err)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def fetch_appointment(appointment_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status, created_at, updated_at "
            "FROM appointments WHERE appointment_id = %s",
            (appointment_id,)
        )
        return cursor.fetchone()
    finally:
        cursor.close()
        conn.close()


def update_appointment(appointment_id, field, value):
    """Update one supported appointment field using static parameterized SQL."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if field == "status":
            cursor.execute(
                "UPDATE appointments SET status = %s WHERE appointment_id = %s",
                (value, appointment_id)
            )
        elif field == "slot_id":
            cursor.execute(
                "UPDATE appointments SET slot_id = %s WHERE appointment_id = %s",
                (value, appointment_id)
            )
        else:
            raise ValueError("Unsupported appointment field")
        conn.commit()
    finally:
        cursor.close()
        conn.close()


def send_notification(appointment_id, notification_type):
    try:
        status, _ = call_service(
            "Notification", "POST", f"{NOTIFICATION_SERVICE_URL}/api/notifications/send",
            json={"appointment_id": appointment_id, "type": notification_type}
        )
        return "SENT" if status == 201 else "FAILED"
    except ServiceUnavailable:
        return "FAILED"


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
    return jsonify({"service": "appointment", "status": "UP", "team_id": TEAM_ID}), 200


@app.route('/api/appointments/book', methods=['POST'])
def book_appointment():
    """Orchestrates a booking (section 6.1). Steps are numbered as in the project document."""
    # ---- Step 1: validate the body ----
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("VALIDATION_ERROR", "Valid JSON object body is required", 400)
    for field in ("patient_id", "doctor_id", "slot_id"):
        if not is_positive_int(data.get(field)):
            return error_response("VALIDATION_ERROR", f"{field} must be a positive integer", 400)
    if "reason" not in data:
        return error_response("VALIDATION_ERROR", "reason is required", 400)
    reason = data["reason"]
    if not isinstance(reason, str):
        return error_response("VALIDATION_ERROR", "reason must be text", 400)
    reason = reason.strip()
    if len(reason) > MAX_REASON_LENGTH:
        return error_response("VALIDATION_ERROR", f"reason must be at most {MAX_REASON_LENGTH} characters", 400)

    patient_id = data["patient_id"]
    doctor_id = data["doctor_id"]
    slot_id = data["slot_id"]

    try:
        # ---- Step 2: the patient must exist ----
        status, _patient = call_service("Patient", "GET", f"{PATIENT_SERVICE_URL}/api/patients/{patient_id}")
        if status == 404:
            return error_response("NOT_FOUND", f"Patient {patient_id} not found", 404)
        if status != 200:
            raise ServiceUnavailable("Patient service returned an unexpected reply")

        # ---- Step 3: the slot must exist and belong to the requested doctor ----
        status, slot = call_service("Doctor", "GET", f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}")
        if status == 404:
            return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
        if status != 200:
            raise ServiceUnavailable("Doctor service returned an unexpected reply")
        if slot.get("doctor_id") != doctor_id:
            return error_response(
                "VALIDATION_ERROR", f"Slot {slot_id} does not belong to doctor {doctor_id}", 400
            )

        # Doctor details for the response (read before reserving so nothing has to be undone)
        status, doctor = call_service("Doctor", "GET", f"{DOCTOR_SERVICE_URL}/api/doctors/{doctor_id}")
        if status == 404:
            return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)
        if status != 200:
            raise ServiceUnavailable("Doctor service returned an unexpected reply")

        # ---- Step 4: reserve the slot (one atomic UPDATE inside the Doctor service) ----
        status, _ = call_service("Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{slot_id}/reserve")
        if status == 409:
            return error_response("SLOT_NOT_AVAILABLE", f"Slot {slot_id} is already booked", 409)
        if status == 404:
            return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
        if status != 200:
            raise ServiceUnavailable("Doctor service returned an unexpected reply")
    except ServiceUnavailable as exc:
        return error_response("SERVICE_UNAVAILABLE", str(exc), 503)
    except Exception as exc:
        app.logger.exception("Unexpected error: %s", exc)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)

    # From here on the slot is reserved: every failure must give it back.

    # ---- Step 5: save the appointment as CONFIRMED in our own table ----
    appointment_id = None
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO appointments (patient_id, doctor_id, slot_id, reason, status) "
            "VALUES (%s, %s, %s, %s, 'CONFIRMED')",
            (patient_id, doctor_id, slot_id, reason)
        )
        conn.commit()
        appointment_id = cursor.lastrowid
    except Exception as exc:
        app.logger.exception("Could not save appointment, releasing slot %s: %s", slot_id, exc)
        release_slot_quietly(slot_id)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()

    # ---- Step 6: create the invoice. If this fails, undo steps 4 and 5 (compensation) ----
    invoice = None
    try:
        status, body = call_service(
            "Billing", "POST", f"{BILLING_SERVICE_URL}/api/billing/invoices",
            json={"appointment_id": appointment_id, "patient_id": patient_id, "doctor_id": doctor_id}
        )
        if status == 201:
            invoice = body
    except ServiceUnavailable:
        invoice = None

    if invoice is None:
        set_status_quietly(appointment_id, "CANCELLED")
        release_slot_quietly(slot_id)
        return error_response(
            "SERVICE_UNAVAILABLE",
            "The invoice could not be created, so the booking was cancelled. Please try again.",
            503
        )

    # ---- Step 7: notify. A failure here never fails the booking ----
    notification_state = "FAILED"
    try:
        status, _ = call_service(
            "Notification", "POST", f"{NOTIFICATION_SERVICE_URL}/api/notifications/send",
            json={"appointment_id": appointment_id, "type": "CONFIRMED"}
        )
        if status == 201:
            notification_state = "SENT"
    except ServiceUnavailable:
        notification_state = "FAILED"

    # ---- Step 8: the booking response ----
    return jsonify({
        "appointment_id": appointment_id,
        "status": "CONFIRMED",
        "doctor": {
            "doctor_id": doctor.get("doctor_id"),
            "name": doctor.get("name"),
            "room": doctor.get("room"),
        },
        "slot": {
            "slot_id": slot.get("slot_id"),
            "slot_date": slot.get("slot_date"),
            "start_time": slot.get("start_time"),
        },
        "invoice": {
            "total": invoice.get("total"),
            "insurance_covered": invoice.get("insurance_covered"),
            "booking_fee": invoice.get("booking_fee"),
        },
        "notification": notification_state,
    }), 201


@app.route('/api/appointments/<int:appointment_id>', methods=['GET'])
def get_appointment(appointment_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status, created_at, updated_at "
            "FROM appointments WHERE appointment_id = %s",
            (appointment_id,)
        )
        appointment = cursor.fetchone()
        if not appointment:
            return error_response("NOT_FOUND", f"Appointment {appointment_id} not found", 404)
        return jsonify(serialize_appointment(appointment)), 200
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


@app.route('/api/appointments', methods=['GET'])
def list_appointments():
    """List by patient, or query a doctor's appointments and resolve slot details."""
    raw_patient_id = request.args.get("patient_id")
    raw_doctor_id = request.args.get("doctor_id")
    if raw_patient_id is not None:
        if not raw_patient_id.strip():
            return error_response("VALIDATION_ERROR", "patient_id must be a positive integer", 400)
        try:
            patient_id = int(raw_patient_id)
        except ValueError:
            return error_response("VALIDATION_ERROR", "patient_id must be a positive integer", 400)
        if patient_id <= 0:
            return error_response("VALIDATION_ERROR", "patient_id must be a positive integer", 400)
        query_by_patient = True
        query_params = (patient_id,)
    elif raw_doctor_id is not None:
        try:
            doctor_id = int(raw_doctor_id)
        except ValueError:
            return error_response("VALIDATION_ERROR", "doctor_id must be a positive integer", 400)
        if doctor_id <= 0:
            return error_response("VALIDATION_ERROR", "doctor_id must be a positive integer", 400)
        date_filter = request.args.get("date")
        if date_filter:
            try:
                datetime.strptime(date_filter, "%Y-%m-%d")
            except ValueError:
                return error_response("VALIDATION_ERROR", "date must use YYYY-MM-DD", 400)
        query_by_patient = False
        query_params = (doctor_id,)
    else:
        return error_response("VALIDATION_ERROR", "patient_id or doctor_id query parameter is required", 400)

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        if query_by_patient:
            cursor.execute(
                "SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status, created_at, updated_at "
                "FROM appointments WHERE patient_id = %s "
                "ORDER BY created_at DESC, appointment_id DESC",
                query_params
            )
        else:
            cursor.execute(
                "SELECT appointment_id, patient_id, doctor_id, slot_id, reason, status, created_at, updated_at "
                "FROM appointments WHERE doctor_id = %s "
                "ORDER BY created_at DESC, appointment_id DESC",
                query_params
            )
        rows = cursor.fetchall()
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

    appointments = [serialize_appointment(row) for row in rows]
    if raw_doctor_id is None:
        return jsonify(appointments), 200

    result = []
    try:
        for appointment in appointments:
            status, slot = call_service(
                "Doctor", "GET", f"{DOCTOR_SERVICE_URL}/api/slots/{appointment['slot_id']}"
            )
            if status == 404:
                continue
            if status != 200:
                raise ServiceUnavailable("Doctor service returned an unexpected reply")
            if request.args.get("date") and slot.get("slot_date") != request.args["date"]:
                continue
            appointment["slot"] = slot
            patient_status, patient = call_service(
                "Patient", "GET", f"{PATIENT_SERVICE_URL}/api/patients/{appointment['patient_id']}"
            )
            if patient_status == 404:
                appointment["patient"] = None
            elif patient_status == 200:
                appointment["patient"] = patient
            else:
                raise ServiceUnavailable("Patient service returned an unexpected reply")
            result.append(appointment)
    except ServiceUnavailable as exc:
        return error_response("SERVICE_UNAVAILABLE", str(exc), 503)
    return jsonify(result), 200


@app.route('/api/appointments/<int:appointment_id>/cancel', methods=['PUT'])
def cancel_appointment(appointment_id):
    """Cancel a CONFIRMED appointment (section 6.2), in the order the document gives.

      1. load it (404) and check CONFIRMED (409);
      2. set the status to CANCELLED with one conditional UPDATE, so only one request can
         perform the transition;
      3. release the slot;
      4. cancel the invoice;
      5. notify (a failure here never fails the cancellation);
      6. return the updated appointment.

    Claiming the status first is what makes the flow safe: a CONFIRMED appointment can
    never end up holding a released slot, which is what would let the same slot be booked
    twice. The two downstream steps treat "already done" as success - a release answering
    409 INVALID_STATUS means the slot is already AVAILABLE, and an invoice cancel
    answering 409 means the invoice is already CANCELLED - so a retry after a partial
    failure completes instead of answering 503 forever. If a downstream step fails for any
    other reason, the earlier steps are compensated and the caller gets the error.
    """
    try:
        appointment = fetch_appointment(appointment_id)
        if not appointment:
            return error_response("NOT_FOUND", f"Appointment {appointment_id} not found", 404)
        if appointment["status"] != "CONFIRMED":
            return error_response("INVALID_STATUS", "Only confirmed appointments can be cancelled", 409)

        # ---- Step 2: claim the cancellation ----
        if not claim_cancellation(appointment_id):
            return error_response("INVALID_STATUS", "Only confirmed appointments can be cancelled", 409)

        # ---- Step 3: release the slot ----
        try:
            release_status, _ = call_service(
                "Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{appointment['slot_id']}/release"
            )
        except ServiceUnavailable:
            restore_confirmed_after_cancel_quietly(appointment_id)
            raise
        if release_status == 404:
            restore_confirmed_after_cancel_quietly(appointment_id)
            return error_response("NOT_FOUND", "Appointment slot not found", 404)
        if release_status == 409:
            app.logger.warning(
                "Cancel: slot %s was already AVAILABLE, continuing", appointment["slot_id"]
            )
        elif release_status != 200:
            restore_confirmed_after_cancel_quietly(appointment_id)
            raise ServiceUnavailable("Doctor service returned an unexpected reply")

        # ---- Step 4: cancel the invoice ----
        try:
            invoice_status, _ = call_service(
                "Billing", "PUT", f"{BILLING_SERVICE_URL}/api/billing/invoices/{appointment_id}/cancel"
            )
        except ServiceUnavailable:
            reserve_slot_quietly(appointment["slot_id"])
            restore_confirmed_after_cancel_quietly(appointment_id)
            raise
        if invoice_status == 409:
            app.logger.warning(
                "Cancel: invoice for appointment %s was already CANCELLED, continuing", appointment_id
            )
        elif invoice_status != 200:
            reserve_slot_quietly(appointment["slot_id"])
            restore_confirmed_after_cancel_quietly(appointment_id)
            if invoice_status == 404:
                return error_response("NOT_FOUND", "Invoice not found", 404)
            raise ServiceUnavailable("Billing service returned an unexpected reply")

        # ---- Steps 5 and 6: notify, then return the updated appointment ----
        updated = fetch_appointment(appointment_id)
        payload = serialize_appointment(updated) if updated else {
            "appointment_id": appointment_id, "status": "CANCELLED"
        }
        payload["notification"] = send_notification(appointment_id, "CANCELLED")
        return jsonify(payload), 200
    except ServiceUnavailable as exc:
        return error_response("SERVICE_UNAVAILABLE", str(exc), 503)
    except mysql.connector.Error as err:
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)


@app.route('/api/appointments/<int:appointment_id>/complete', methods=['PUT'])
def complete_appointment(appointment_id):
    """Complete a confirmed appointment and count the visit exactly once.

    Order of operations, and why it is safe against a partial failure either way:
      1. claim CONFIRMED -> COMPLETED with one conditional UPDATE, so only one request
         can ever win the transition;
      2. ask the Patient Service to count the visit, sending appointment_id as an
         idempotency key;
      3. if that call fails, compensate the claim back to CONFIRMED and return the error.

    If the visit call never lands, the appointment is CONFIRMED again, so the retry
    succeeds and the loyalty count is not lost. If the call did land but the reply was
    lost (timeout), the retry sends the same key and the Patient Service reports the
    visit as already counted instead of incrementing it twice. The visit is never
    counted without the appointment being COMPLETED, because the status is committed
    before the call and only reverted when the call failed.
    """
    try:
        appointment = fetch_appointment(appointment_id)
        if not appointment:
            return error_response("NOT_FOUND", f"Appointment {appointment_id} not found", 404)
        if appointment["status"] != "CONFIRMED":
            return error_response("INVALID_STATUS", "Only confirmed appointments can be completed", 409)

        if not claim_for_completion(appointment_id):
            return error_response("INVALID_STATUS", "Only confirmed appointments can be completed", 409)

        try:
            visit_status, visit_body = call_service(
                "Patient", "PUT", f"{PATIENT_SERVICE_URL}/api/patients/{appointment['patient_id']}/visits",
                json={"appointment_id": appointment_id}
            )
        except ServiceUnavailable:
            restore_confirmed_quietly(appointment_id)
            return error_response(
                "SERVICE_UNAVAILABLE",
                "The visit could not be recorded, so the appointment was left CONFIRMED. Please retry.",
                503
            )

        if visit_status == 404:
            restore_confirmed_quietly(appointment_id)
            return error_response("NOT_FOUND", "Patient not found", 404)
        if visit_status != 200:
            restore_confirmed_quietly(appointment_id)
            return error_response(
                "SERVICE_UNAVAILABLE",
                "The visit could not be recorded, so the appointment was left CONFIRMED. Please retry.",
                503
            )

        completed_visits = visit_body.get("completed_visits") if isinstance(visit_body, dict) else None
        return jsonify({"appointment_id": appointment_id, "status": "COMPLETED",
                        "completed_visits": completed_visits,
                        "notification": send_notification(appointment_id, "COMPLETED")}), 200
    except ServiceUnavailable as exc:
        return error_response("SERVICE_UNAVAILABLE", str(exc), 503)
    except mysql.connector.Error as err:
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)


@app.route('/api/appointments/<int:appointment_id>/reschedule', methods=['PUT'])
def reschedule_appointment(appointment_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not is_positive_int(data.get("new_slot_id")):
        return error_response("VALIDATION_ERROR", "new_slot_id must be a positive integer", 400)
    try:
        appointment = fetch_appointment(appointment_id)
        if not appointment:
            return error_response("NOT_FOUND", f"Appointment {appointment_id} not found", 404)
        if appointment["status"] != "CONFIRMED":
            return error_response("INVALID_STATUS", "Only confirmed appointments can be rescheduled", 409)
        new_slot_id = data["new_slot_id"]
        status, new_slot = call_service("Doctor", "GET", f"{DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}")
        if status == 404:
            return error_response("NOT_FOUND", f"Slot {new_slot_id} not found", 404)
        if status != 200:
            raise ServiceUnavailable("Doctor service returned an unexpected reply")
        if new_slot.get("doctor_id") != appointment["doctor_id"]:
            return error_response("VALIDATION_ERROR", "New slot must belong to the same doctor", 400)
        if new_slot.get("status") != "AVAILABLE":
            return error_response("SLOT_NOT_AVAILABLE", "New slot is not available", 409)
        status, _ = call_service("Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}/reserve")
        if status == 404:
            return error_response("NOT_FOUND", f"Slot {new_slot_id} not found", 404)
        if status == 409:
            return error_response("SLOT_NOT_AVAILABLE", "New slot is not available", 409)
        if status != 200:
            raise ServiceUnavailable("Doctor service returned an unexpected reply")
        try:
            status, _ = call_service(
                "Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{appointment['slot_id']}/release"
            )
        except ServiceUnavailable:
            try:
                call_service("Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}/release")
            except ServiceUnavailable:
                app.logger.error("Could not release newly reserved slot %s after Doctor outage", new_slot_id)
            raise
        if status != 200:
            try:
                call_service("Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}/release")
            except ServiceUnavailable:
                app.logger.error("Could not release newly reserved slot %s after reschedule failure", new_slot_id)
            if status == 404:
                return error_response("NOT_FOUND", "Current appointment slot not found", 404)
            raise ServiceUnavailable("Doctor service could not release the current slot")
        try:
            update_appointment(appointment_id, "slot_id", new_slot_id)
        except mysql.connector.Error:
            call_service("Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{appointment['slot_id']}/reserve")
            call_service("Doctor", "PUT", f"{DOCTOR_SERVICE_URL}/api/slots/{new_slot_id}/release")
            raise
        return jsonify({"appointment_id": appointment_id, "status": "CONFIRMED",
                        "slot": new_slot, "notification": send_notification(appointment_id, "RESCHEDULED")}), 200
    except ServiceUnavailable as exc:
        return error_response("SERVICE_UNAVAILABLE", str(exc), 503)
    except mysql.connector.Error as err:
        app.logger.error("Database error: %s", err)
        return error_response("INTERNAL_ERROR", "Internal server error", 500)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=SERVICE_PORT, debug=False)
