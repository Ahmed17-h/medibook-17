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
