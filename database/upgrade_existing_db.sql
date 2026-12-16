-- MediBook-17 (Team T=17): non-destructive upgrade for a database that already exists.
-- Run this as a MySQL administrator (root) instead of re-running schema.sql when you
-- already have data and do not want to drop anything. Safe to run more than once.
USE clinic_system;

-- Idempotency keys for visit counting (Patient Service, owned by M3).
CREATE TABLE IF NOT EXISTS visit_log (
    appointment_id INT PRIMARY KEY,
    patient_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
);

-- Least-privilege application account (owned by M1): SELECT, INSERT, UPDATE only.
CREATE USER IF NOT EXISTS 'clinic_user'@'localhost' IDENTIFIED BY 'Clinic_user_17_pw';
CREATE USER IF NOT EXISTS 'clinic_user'@'127.0.0.1' IDENTIFIED BY 'Clinic_user_17_pw';
GRANT SELECT, INSERT, UPDATE ON clinic_system.* TO 'clinic_user'@'localhost';
GRANT SELECT, INSERT, UPDATE ON clinic_system.* TO 'clinic_user'@'127.0.0.1';
FLUSH PRIVILEGES;
