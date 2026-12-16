# MediBook-17 Clinic Appointment System

**Course:** IS434 Service-Oriented Architecture  
**Team:** T=17 (six members, M1-M6)  
**Clinic:** MediBook-17  
**Booking fee:** 37 EGP  
**Loyalty threshold:** 5 completed visits

**Approach:** hand-written SQL with `mysql-connector-python` (the official approach in the
project document), not the optional Lab 08 tools (SQLAlchemy, Flask-Migrate, Flask-RESTful).

## Team members

| Member | Full name | Student ID | Area of ownership |
| --- | --- | --- | --- |
| M1 | Ahmed Mahmoud Ibrahim | 20230650 | Database and Billing Service |
| M2 | Mahmoud Ahmed Ibrahim | 20230368 | Doctor and Schedule Service |
| M3 | Abdulerahman Ashraf Mohamed | 20231094 | Patient Service |
| M4 | Ahmed Mohamed Ali | 20230033 | Appointment Service (orchestration) |
| M5 | Ibrahim Hamdy Mohamed | 20231002 | Notification Service, Postman collection, README |
| M6 | Mahmoud Ali Anwar | 20230374 | JSP pages and Servlets |

## Architecture and ownership

The system uses five Flask services, each of which writes only to its owned database tables. Appointment orchestration uses HTTP APIs for all cross-service operations.

| Component | Port | Owns / responsibility |
| --- | ---: | --- |
| MySQL `clinic_system` | 3306 | Shared schema; each service writes only its own tables |
| Appointment Service | 5001 | M4; orchestration and `appointments` |
| Doctor & Schedule Service | 5002 | M2; `doctors`, `slots`, atomic reserve/release |
| Billing Service | 5003 | M1; `insurance_plans`, `invoices`, Decimal pricing |
| Patient Service | 5004 | M3; `patients`, `visit_log`, registration, visits and patient view |
| Notification Service | 5005 | M5; `notification_log`, EMAIL/SMS message logging |
| JSP + Jakarta Servlet Web App | Tomcat configured port (8080 by default; 8081 is also supported) | M6; UI and servlet adapters |

## Prerequisites

- Python 3.10+ and the packages listed in `requirements.txt` (one copy in the repository
  root and one in each `services/<name>/` folder; the files are identical)
- MySQL 8 or compatible MariaDB listening on port 3306
- Java JDK 17+, Apache Tomcat 10, Tomcat `servlet-api.jar`
- The Gson jar in `webapp/web/WEB-INF/lib`

## Setup and run

### 1. MySQL

Start MySQL, then from a MySQL client connected as an administrator (root) run:

```sql
SOURCE database/schema.sql;
SOURCE database/sample_data.sql;
```

`schema.sql` creates the database, the tables, and the least-privilege application account `clinic_user` (SELECT, INSERT and UPDATE on `clinic_system` only, no DDL, no DELETE and no other schema). The seed file inserts five doctors, twenty slots and three insurance plans. `visit_log` is an addition to the schema in the project document: it is owned by the Patient Service and holds one row per counted visit.

If the database already exists and you do not want to recreate it, run `database/upgrade_existing_db.sql` instead. It only adds the `visit_log` table and the application account, drops nothing, and is safe to run more than once.

### 2. Database account and environment variables

The services never connect as root. Each service reads its connection settings from the environment, with these defaults:

| Variable | Default | Meaning |
| --- | --- | --- |
| `DB_HOST` | `localhost` | MySQL host |
| `DB_PORT` | `3306` | MySQL port |
| `DB_USER` | `clinic_user` | least-privilege application account |
| `DB_PASSWORD` | none, required | must match the password set in `schema.sql` |
| `DB_NAME` | `clinic_system` | database name |

`DB_PASSWORD` has no default on purpose: if it is missing, a service stops at startup with a message saying what to set, instead of silently falling back to an empty root password. The demo password created by `schema.sql` is `Clinic_user_17_pw`; change it in both places for anything beyond a local demo.

Set the variables in the same shell that starts the services.

PowerShell:

```powershell
$env:DB_USER="clinic_user"; $env:DB_PASSWORD="Clinic_user_17_pw"
$env:DB_HOST="localhost"; $env:DB_PORT="3306"; $env:DB_NAME="clinic_system"
```

bash:

```bash
export DB_USER=clinic_user DB_PASSWORD=Clinic_user_17_pw
export DB_HOST=localhost DB_PORT=3306 DB_NAME=clinic_system
```

### 3. Python services

From the repository root, create and activate a virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Run each command in its own terminal, after setting the environment variables above:

```powershell
python services/appointment/app.py
python services/doctor/app.py
python services/billing/app.py
python services/patient/app.py
python services/notification/app.py
```

The default ports are 5001-5005 in that order. Each service's `config.py` supports the `*_SERVICE_URL` variables, database variables, and `REQUEST_TIMEOUT=3` seconds. Start Appointment before Notification because Notification looks up appointments while generating messages.

### 4. Web app on Tomcat 10

Set `TOMCAT_HOME` or pass the install path to the build script:

```powershell
cd webapp
.\build.ps1 -TomcatHome "C:\path\to\apache-tomcat-10.1"
```

Deploy the contents of `webapp/web/` as the `medibook` application under Tomcat's `webapps` directory and start Tomcat. Use the configured HTTP connector port (8080 by default; set 8081 in Tomcat if required by your deployment). Service URLs and clinic/team settings for Java are in `config.properties` and `webapp/src/config.properties`.

### 5. Postman

Import `postman/medibook-17.postman_collection.json`. Run the Phase 1 and Phase 2 folders in order against a clean database. Phase 3 folders provide lifecycle operations and negative assertions. Use a patient ID created by the collection or supply `patient_id` in collection variables. The outage scenarios are manual: stop exactly the named service, run the corresponding request, then restart that service. Do not run the outage folder as part of the normal all-services collection run.

## Phase 3 API behavior

- Billing: `PUT /api/billing/invoices/{appointment_id}/cancel`; only `ISSUED` invoices transition to `CANCELLED`.
- Patient: `GET /api/patients/{patient_id}/appointments` combines a password-free profile with the Appointment Service list.
- Patient visits: `PUT /api/patients/{patient_id}/visits` atomically increments `completed_visits`. It accepts an optional body field `{"appointment_id": n}`, which acts as an idempotency key: the key is stored in `visit_log` in the same transaction as the increment, so the same appointment can be counted at most once. Without the field the endpoint keeps the original single-increment behaviour.
- Appointment: book, cancel, complete, reschedule, get by ID, list by patient, or query `GET /api/appointments?doctor_id={id}&date=YYYY-MM-DD` (date optional).
- Appointment cancel returns the full updated appointment (`appointment_id`, `patient_id`, `doctor_id`, `slot_id`, `reason`, `status`, `created_at`, `updated_at`) together with `notification`. It runs section 6.2 in order: the status becomes `CANCELLED` with one conditional `UPDATE ... WHERE status = 'CONFIRMED'`, then the slot is released, then the invoice is cancelled, then the patient is notified. Because the status is claimed first, a `CONFIRMED` appointment can never be left holding a released slot. A release answering `409 INVALID_STATUS` (the slot is already `AVAILABLE`) and an invoice cancel answering `409` (the invoice is already `CANCELLED`) are both treated as success, so a retry after a partial failure finishes the cancellation instead of answering `503` for good.
- Appointment complete (`PUT /api/appointments/{id}/complete`) claims the appointment with one conditional `UPDATE ... WHERE status = 'CONFIRMED'`, so only one request can perform the transition, then asks the Patient Service to count the visit with `appointment_id` as the idempotency key. If that call fails, the claim is compensated back to `CONFIRMED` and the caller receives `503`, so a retry completes the appointment and the loyalty visit is not lost. If the call succeeded but the reply was lost, the retry sends the same key and the visit is reported as already counted instead of being counted twice. A visit is never counted while the appointment is not `COMPLETED`, and an appointment is never left `COMPLETED` without its visit counted.
- Doctor: release only a `BOOKED` slot, making it `AVAILABLE` for a later reservation.
- Web: patient appointments with doctor name and slot date/time, cancellation, same-doctor rescheduling, doctor/date dashboard and completion actions.

Inter-service requests use a three-second timeout. Connection failures and downstream 5xx responses produce JSON `503 SERVICE_UNAVAILABLE`. A failed invoice during booking triggers compensation: release the reserved slot and mark the new appointment `CANCELLED`. Notification failures do not undo completed business actions and are reported as `"notification": "FAILED"`. Money is calculated with `Decimal` and `ROUND_HALF_UP`; the UI renders amounts as `%.2f EGP`.

All service errors use `{"error":{"code":"UPPER_SNAKE_CODE","message":"..."}}`. SQL values use bound `%s` parameters. The appointment service is the only writer of appointment status/slot assignments; it calls each owning service for other state changes.

## Database reset for repeatable demos

Run this as a MySQL administrator (root), not as `clinic_user`, which has no DELETE
privilege. Use it only on a local demo database; it deletes application data and restores
slots:

```sql
DELETE FROM clinic_system.notification_log;
DELETE FROM clinic_system.invoices;
DELETE FROM clinic_system.appointments;
DELETE FROM clinic_system.visit_log;
DELETE FROM clinic_system.patients;
UPDATE clinic_system.slots SET status = 'AVAILABLE';
```

`visit_log` is deleted before `patients` because it references that table.

## API collection

The Postman collection includes Phase 1 and 2 contracts, Phase 3 cancel/complete/reschedule and doctor query operations, invalid state checks and manually triggered outage cases. Keep all five services and MySQL running for lifecycle requests.
