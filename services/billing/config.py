import os

TEAM_ID = 17
CLINIC_NAME = "MediBook-17"
BOOKING_FEE = 37
LOYALTY_THRESHOLD = 5
SERVICE_PORT = 5003

APPOINTMENT_SERVICE_URL = os.getenv('APPOINTMENT_SERVICE_URL', 'http://127.0.0.1:5001')
DOCTOR_SERVICE_URL = os.getenv('DOCTOR_SERVICE_URL', 'http://127.0.0.1:5002')
BILLING_SERVICE_URL = os.getenv('BILLING_SERVICE_URL', 'http://127.0.0.1:5003')
PATIENT_SERVICE_URL = os.getenv('PATIENT_SERVICE_URL', 'http://127.0.0.1:5004')
NOTIFICATION_SERVICE_URL = os.getenv('NOTIFICATION_SERVICE_URL', 'http://127.0.0.1:5005')

DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 3306)),
    'user': os.getenv('DB_USER', 'root'),
    'password': os.getenv('DB_PASSWORD', ''),
    'database': os.getenv('DB_NAME', 'clinic_system')
}
