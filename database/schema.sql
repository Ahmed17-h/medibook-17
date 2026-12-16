-- MediBook-17 Database Schema (Team T=17)
CREATE DATABASE IF NOT EXISTS clinic_system;
USE clinic_system;

-- Doctor & Schedule Service Tables (Owned by M2)
CREATE TABLE IF NOT EXISTS doctors (
    doctor_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    specialty VARCHAR(50) NOT NULL,
    consultation_fee DECIMAL(10,2) NOT NULL,
    room VARCHAR(20)
);

CREATE TABLE IF NOT EXISTS slots (
    slot_id INT PRIMARY KEY AUTO_INCREMENT,
    doctor_id INT NOT NULL,
    slot_date DATE NOT NULL,
    start_time TIME NOT NULL,
    status ENUM('AVAILABLE', 'BOOKED') NOT NULL DEFAULT 'AVAILABLE',
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id),
    UNIQUE (doctor_id, slot_date, start_time)
);

-- Patient Service Table (Owned by M3)
CREATE TABLE IF NOT EXISTS patients (
    patient_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    insurance_plan_code VARCHAR(20) NULL,
    completed_visits INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Idempotency keys for visit counting: one row per completed appointment, so a retried
-- complete (or a retried PUT /visits) cannot count the same visit twice.
CREATE TABLE IF NOT EXISTS visit_log (
    appointment_id INT PRIMARY KEY,
    patient_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id)
);

-- Appointment Service Table (Owned by M4)
CREATE TABLE IF NOT EXISTS appointments (
    appointment_id INT PRIMARY KEY AUTO_INCREMENT,
    patient_id INT NOT NULL,
    doctor_id INT NOT NULL,
    slot_id INT NOT NULL,
    reason VARCHAR(255),
    status ENUM('CONFIRMED', 'CANCELLED', 'COMPLETED') NOT NULL DEFAULT 'CONFIRMED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Billing Service Tables (Owned by M1)
CREATE TABLE IF NOT EXISTS insurance_plans (
    plan_code VARCHAR(20) PRIMARY KEY,
    plan_name VARCHAR(100) NOT NULL,
    coverage_percent DECIMAL(5,2) NOT NULL,
    max_coverage DECIMAL(10,2) NOT NULL
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id INT PRIMARY KEY AUTO_INCREMENT,
    appointment_id INT NOT NULL UNIQUE,
    patient_id INT NOT NULL,
    consultation_fee DECIMAL(10,2) NOT NULL,
    loyalty_discount DECIMAL(10,2) NOT NULL,
    insurance_covered DECIMAL(10,2) NOT NULL,
    booking_fee DECIMAL(10,2) NOT NULL,
    total DECIMAL(10,2) NOT NULL,
    status ENUM('ISSUED', 'CANCELLED') NOT NULL DEFAULT 'ISSUED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Notification Service Table (Owned by M5)
CREATE TABLE IF NOT EXISTS notification_log (
    notification_id INT PRIMARY KEY AUTO_INCREMENT,
    appointment_id INT NOT NULL,
    patient_id INT NOT NULL,
    channel ENUM('EMAIL', 'SMS') NOT NULL,
    type VARCHAR(30) NOT NULL,
    message TEXT NOT NULL,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Least-privilege application account (owned by M1)
-- Run this script as a MySQL administrator (root). The five services and the web app
-- never connect as root: they use clinic_user, which can only read and write rows in
-- clinic_system (SELECT, INSERT, UPDATE - the grant the project document asks for), with
-- no DDL, no DELETE, no other schema and no GRANT rights.
-- The password below is the local demo value; set DB_PASSWORD to it (or change both)
-- before starting the services. See README, "Database account and environment variables".
CREATE USER IF NOT EXISTS 'clinic_user'@'localhost' IDENTIFIED BY 'Clinic_user_17_pw';
CREATE USER IF NOT EXISTS 'clinic_user'@'127.0.0.1' IDENTIFIED BY 'Clinic_user_17_pw';
GRANT SELECT, INSERT, UPDATE ON clinic_system.* TO 'clinic_user'@'localhost';
GRANT SELECT, INSERT, UPDATE ON clinic_system.* TO 'clinic_user'@'127.0.0.1';
FLUSH PRIVILEGES;
