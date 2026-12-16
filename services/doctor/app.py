from datetime import datetime
from flask import Flask, jsonify, request
import mysql.connector
from config import DB_CONFIG, SERVICE_PORT, TEAM_ID

app = Flask(__name__)


def get_db_connection():
    """Create and return a MySQL connection using configured settings."""
    return mysql.connector.connect(**DB_CONFIG)


def error_response(code, message, status_code):
    """Return a unified JSON error response."""
    return jsonify({"error": {"code": code, "message": message}}), status_code


def serialize_slot(slot):
    """Convert date and timedelta fields in a slot row to JSON-safe strings."""
    slot['slot_date'] = slot['slot_date'].isoformat()
    slot['start_time'] = (datetime.min + slot['start_time']).strftime('%H:%M')
    return slot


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
    return jsonify({"service": "doctor", "status": "UP", "team_id": TEAM_ID}), 200


@app.route('/api/doctors', methods=['GET'])
def get_doctors():
    specialty = request.args.get('specialty')
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        if specialty and specialty.strip():
            cursor.execute(
                "SELECT doctor_id, name, specialty, consultation_fee, room "
                "FROM doctors WHERE specialty = %s",
                (specialty.strip(),)
            )
        else:
            cursor.execute(
                "SELECT doctor_id, name, specialty, consultation_fee, room FROM doctors"
            )
        doctors = cursor.fetchall()
        for doc in doctors:
            doc['consultation_fee'] = float(doc['consultation_fee'])
        return jsonify(doctors), 200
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


@app.route('/api/doctors/<int:doctor_id>', methods=['GET'])
def get_doctor(doctor_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT doctor_id, name, specialty, consultation_fee, room "
            "FROM doctors WHERE doctor_id = %s",
            (doctor_id,)
        )
        doctor = cursor.fetchone()
        if not doctor:
            return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)
        doctor['consultation_fee'] = float(doctor['consultation_fee'])
        return jsonify(doctor), 200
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


@app.route('/api/doctors/<int:doctor_id>/slots', methods=['GET'])
def get_slots(doctor_id):
    date_param = request.args.get('date')
    if date_param is not None:
        date_param = date_param.strip()
        if date_param:
            try:
                datetime.strptime(date_param, '%Y-%m-%d')
            except ValueError:
                return error_response(
                    "VALIDATION_ERROR",
                    "Invalid date format. Expected YYYY-MM-DD",
                    400
                )

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT doctor_id FROM doctors WHERE doctor_id = %s", (doctor_id,))
        if not cursor.fetchone():
            return error_response("NOT_FOUND", f"Doctor {doctor_id} not found", 404)

        if date_param:
            cursor.execute(
                "SELECT slot_id, doctor_id, slot_date, start_time, status "
                "FROM slots WHERE doctor_id = %s AND status = 'AVAILABLE' AND slot_date = %s "
                "ORDER BY slot_date ASC, start_time ASC",
                (doctor_id, date_param)
            )
        else:
            cursor.execute(
                "SELECT slot_id, doctor_id, slot_date, start_time, status "
                "FROM slots WHERE doctor_id = %s AND status = 'AVAILABLE' "
                "ORDER BY slot_date ASC, start_time ASC",
                (doctor_id,)
            )
        slots = [serialize_slot(slot) for slot in cursor.fetchall()]
        return jsonify(slots), 200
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


@app.route('/api/slots/<int:slot_id>', methods=['GET'])
def get_slot(slot_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT slot_id, doctor_id, slot_date, start_time, status "
            "FROM slots WHERE slot_id = %s",
            (slot_id,)
        )
        slot = cursor.fetchone()
        if not slot:
            return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
        return jsonify(serialize_slot(slot)), 200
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


@app.route('/api/slots/<int:slot_id>/reserve', methods=['PUT'])
def reserve_slot(slot_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE slots SET status = 'BOOKED' WHERE slot_id = %s AND status = 'AVAILABLE'",
            (slot_id,)
        )
        conn.commit()
        if cursor.rowcount == 0:
            cursor.execute("SELECT slot_id FROM slots WHERE slot_id = %s", (slot_id,))
            if not cursor.fetchone():
                return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
            return error_response("SLOT_NOT_AVAILABLE", f"Slot {slot_id} is already booked", 409)
        return jsonify({"message": "Slot reserved successfully"}), 200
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


@app.route('/api/slots/<int:slot_id>/release', methods=['PUT'])
def release_slot(slot_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE slots SET status = 'AVAILABLE' WHERE slot_id = %s AND status = 'BOOKED'",
            (slot_id,)
        )
        conn.commit()
        if cursor.rowcount == 0:
            cursor.execute("SELECT slot_id FROM slots WHERE slot_id = %s", (slot_id,))
            if not cursor.fetchone():
                return error_response("NOT_FOUND", f"Slot {slot_id} not found", 404)
            return error_response("INVALID_STATUS", f"Slot {slot_id} is not currently BOOKED", 409)
        return jsonify({"message": "Slot released successfully"}), 200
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
