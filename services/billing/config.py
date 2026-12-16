import os

TEAM_ID = 17
CLINIC_NAME = "MediBook-17"
BOOKING_FEE = 37
LOYALTY_THRESHOLD = 5
LOYALTY_DISCOUNT_PERCENT = 10
SERVICE_PORT = 5003

APPOINTMENT_SERVICE_URL = os.getenv('APPOINTMENT_SERVICE_URL', 'http://127.0.0.1:5001')
DOCTOR_SERVICE_URL = os.getenv('DOCTOR_SERVICE_URL', 'http://127.0.0.1:5002')
BILLING_SERVICE_URL = os.getenv('BILLING_SERVICE_URL', 'http://127.0.0.1:5003')
PATIENT_SERVICE_URL = os.getenv('PATIENT_SERVICE_URL', 'http://127.0.0.1:5004')
NOTIFICATION_SERVICE_URL = os.getenv('NOTIFICATION_SERVICE_URL', 'http://127.0.0.1:5005')

def _required(name, default=None):
    """Read a setting that must be present, failing with a message that says how to fix it."""
    value = os.getenv(name, default)
    if value is None or not str(value).strip():
        raise RuntimeError(
            f"{name} is not set. The services connect as the least-privilege MySQL account "
            f"clinic_user, not root: set DB_USER and DB_PASSWORD before starting them "
            f"(see README, 'Database account and environment variables')."
        )
    return value


DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 3306)),
    'user': _required('DB_USER', 'clinic_user'),
    'password': _required('DB_PASSWORD'),
    'database': os.getenv('DB_NAME', 'clinic_system')
}

# Calls to other services must never hang (ground rule 5)
REQUEST_TIMEOUT = 3
