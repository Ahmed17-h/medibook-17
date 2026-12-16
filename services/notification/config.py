# ===== Team parameters (set T to your team number when you receive it) =====
T = 17                                   # TODO: change to your team number
CLINIC_NAME = f"MediBook-{T}"
BOOKING_FEE = 20 + T                    # EGP, never covered by insurance
LOYALTY_THRESHOLD = 3 + (T % 3)         # completed visits
LOYALTY_DISCOUNT_PERCENT = 10

# ===== This service =====
SERVICE_NAME = "notification"
PORT = 5005

# ===== Database =====
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "clinic_user",
    "password": "choose_a_password",    # TODO: same password as database/schema.sql
    "database": "clinic_system",
}

# ===== Other services (never hard-code these elsewhere) =====
APPOINTMENT_URL  = "http://localhost:5001"
DOCTOR_URL       = "http://localhost:5002"
BILLING_URL      = "http://localhost:5003"
PATIENT_URL      = "http://localhost:5004"
NOTIFICATION_URL = "http://localhost:5005"

REQUEST_TIMEOUT = 3                     # seconds, ground rule 5
