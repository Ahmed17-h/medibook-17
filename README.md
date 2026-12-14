# MediBook-T  (replace T with your team number)

IS434 Service-Oriented Architecture, Clinic Appointment System.

## Team
| Name | ID | Owns |
|------|----|------|
|    Ahmed Mohamed  |    | Doctor & Schedule (5002) |
|  Ibrahim    |    | Patient (5004) |
|  Mahmoud Ali    |    | Billing (5003) |
|   Abdulrahman   |    | Appointment (5001) |
|  Mahmoud Ahmed    |    | Notification (5005) |
| Ahmed Mahmoud    |    | JSP web app (8080) |

Team number **T = ?**  (booking fee = 20+T, loyalty threshold = 3+(T mod 3))

## Approach
Hand-written SQL with mysql-connector-python (official approach).

## How to run
1. MySQL 8: `mysql -u root -p < database/schema.sql` then `mysql -u root -p < database/sample_data.sql`
2. For each service in `services/*`:
   ```
   python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```
3. Deploy `webapp/` on Tomcat 10.x -> http://localhost:8080
4. Health check: `GET http://localhost:500X/health`

## Ports
| Service | Port |
|---|---|
| Web app | 8080 |
| Appointment | 5001 |
| Doctor & Schedule | 5002 |
| Billing | 5003 |
| Patient | 5004 |
| Notification | 5005 |

# MediBook-17: Clinic Appointment System (Phase 2)

**Course:** IS434 Service-Oriented Architecture  
**Team Number:** 17  
**Clinic Name:** MediBook-17  
**Booking Fee:** 37 EGP (`20 + 17`)  
**Loyalty Threshold:** 5 visits (`3 + (17 mod 3)`)

## Repository Structure & Services

| Component | Path | Port | Responsibility |
| --- | --- | --- | --- |
| Database Schema & Seed Data | `database/schema.sql`, `database/sample_data.sql` | 3306 | MySQL `clinic_system` tables and initial seed data (5 doctors, 20 slots, 3 plans) |
| Appointment Service | `services/appointment/` | 5001 | Orchestrator: `book` (8 steps with compensation), get one appointment, list a patient's appointments |
| Doctor & Schedule Service | `services/doctor/` | 5002 | Doctors catalog, available slots listing/sorting, atomic slot reserve/release |
| Billing Service | `services/billing/` | 5003 | Insurance plans, price quote (loyalty discount + insurance + booking fee, `Decimal`) and invoices |
| Patient Service | `services/patient/` | 5004 | Patient registration (with Billing check), login, profile lookup, visit counter |
| Notification Service | `services/notification/` | 5005 | Builds the EMAIL + SMS (prints to the console) and logs 2 rows in `notification_log` |
| Web Application | `webapp/` | 8080 | Tomcat 10 JSP + Jakarta Servlets UI: register, login, doctors, slots, **book** (price breakdown), **confirmation** |
| API Test Suite | `postman/medibook-17.postman_collection.json` | — | Postman Collection v2.1: Phase 1 and Phase 2 happy paths, error cases and manual failure tests (503) |

## Prerequisites
- **Python 3.10+** with packages from `requirements.txt` (`flask`, `mysql-connector-python`, `requests`, `werkzeug`)
- **MySQL 8** (or MariaDB compatible instance) running on port `3306`
- **Java JDK 17+** (`javac`) and **Apache Tomcat 10** (`jakarta.servlet`)

## Setup & Run Instructions

### 1. Database Setup
Execute the schema and seed scripts on MySQL:
```sql
SOURCE database/schema.sql;
SOURCE database/sample_data.sql;
```
This creates `clinic_system` with **5 doctors**, **20 available slots**, and **3 insurance plans** (`BASIC`, `GOLD`, `STAFF`).

### 2. Python Microservices (Ports 5001–5005)
Install Python dependencies:
```bash
pip install -r requirements.txt
```

Optional environment variables (defaults in each `services/*/config.py`):
- `DB_HOST` (default: `localhost`)
- `DB_PORT` (default: `3306`)
- `DB_USER` (default: `root`)
- `DB_PASSWORD` (default: `""`)
- `DB_NAME` (default: `clinic_system`)
- `APPOINTMENT_SERVICE_URL`, `DOCTOR_SERVICE_URL`, `BILLING_SERVICE_URL`, `PATIENT_SERVICE_URL`, `NOTIFICATION_SERVICE_URL`

Start each service in its own terminal:
```bash
python services/appointment/app.py
python services/doctor/app.py
python services/billing/app.py
python services/patient/app.py
python services/notification/app.py
```

### 3. Web Application (Tomcat 10 — Port 8080)
Service URLs for the web app are configured in `config.properties` (and `webapp/src/config.properties`).

Compile the Servlets and stage `WEB-INF/classes` on Windows PowerShell:
```powershell
cd webapp
.\build.ps1 -TomcatHome "C:\path\to\apache-tomcat-10.1"
```
Deploy `webapp/web/` (e.g., as `medibook` or `ROOT`) into Tomcat 10's `webapps/` directory and start Tomcat on port `8080`.

### 4. API Verification (Postman)
Import `postman/medibook-17.postman_collection.json` into Postman.

- **Folders 1-7** are run in order on a fresh database with all five services running (Runner: select folders 1-7).
  They cover `/health`, Billing plans, Doctor & Slots, Patient, **Billing quote and invoices**, **Appointment booking** and **Notification**, with every error case (`400`, `401`, `404`, `409`).
- **Folder 8 (Manual Failure Tests)** needs one service stopped at a time (each sub-folder says which one) and checks the `503 SERVICE_UNAVAILABLE` answers, the compensation (slot released, appointment `CANCELLED`) and `notification: FAILED`.
  Do not run the whole collection with this folder.

Re-running: folders 5-7 can be repeated (each run books the next free slot of Dr. Salma Adel, who has 4 slots). Folder 4 registers fixed e-mails, so on a second run those requests return `409`; to start again clean:
```sql
DELETE FROM clinic_system.notification_log;
DELETE FROM clinic_system.invoices;
DELETE FROM clinic_system.appointments;
DELETE FROM clinic_system.patients;
UPDATE clinic_system.slots SET status = 'AVAILABLE';
```

## Phase 2: How a booking works

`POST /api/appointments/book` (Appointment Service, port 5001) runs these steps:

1. Validate the body (`patient_id`, `doctor_id`, `slot_id`, `reason`) -> `400`.
2. Patient service: the patient must exist -> `404`.
3. Doctor service: the slot must exist (`404`) and belong to the requested doctor (`400`).
4. Doctor service: reserve the slot with one atomic `UPDATE` -> `409 SLOT_NOT_AVAILABLE` if it is taken.
5. Save the appointment as `CONFIRMED`.
6. Billing service: create the invoice. **If this fails** the slot is released, the appointment is set to `CANCELLED` and the answer is `503`.
7. Notification service: send the `CONFIRMED` message. **If this fails** the booking still succeeds with `"notification": "FAILED"`.
8. `201` with the booking, the invoice summary and the notification state.

| Service | Phase 2 endpoints |
| --- | --- |
| Billing (5003) | `POST /api/billing/quote`, `POST /api/billing/invoices`, `GET /api/billing/invoices/{appointment_id}` |
| Appointment (5001) | `POST /api/appointments/book`, `GET /api/appointments/{id}`, `GET /api/appointments?patient_id=` |
| Notification (5005) | `POST /api/notifications/send`, `GET /api/notifications?patient_id=` |

Price rule (team 17: booking fee 37 EGP, loyalty threshold 5 visits): `fee - 10% loyalty discount (if visits >= 5)`, minus insurance (`coverage_percent`, capped by `max_coverage`), plus the 37 EGP booking fee. Example: GOLD patient with 6 visits and Dr. Mona Khaled (600) pays `540 - 432 + 37 = 145.00 EGP`.

Web flow: `slots` page -> **Book** -> `quote` (shows details and price) -> **Confirm Booking** (`book`) -> `confirmation.jsp`.
The EMAIL and SMS appear in the console of the Notification service. Start all five Flask services before booking: the Notification service calls the Appointment service back, so Appointment must be running with its threaded dev server (the default).
