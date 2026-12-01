# FITCORE Gym Administration Pro

Python + Streamlit + SQLite gym administration web application.

## Modules
- Admin login and dashboard
- Member registration, search, status and membership payments
- Trainer management and salary records
- QR code generation and QR-value attendance check-in (camera decoding is not included)
- Diet and workout plan records
- Personal training packages
- Membership expiry report and WhatsApp click-to-chat reminders
- Expense management and operational reports
- CSV/data tables via Streamlit

## Run locally
Python 3.10+ is required.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501.

## Demo login
Username: `admin`
Password: `admin123`

Change the demo password in Settings. The demo password hashing is not production-grade.

## WhatsApp
Messages open in WhatsApp with prefilled text; a staff member must review and send. Fully automated messages require the official WhatsApp Business Platform, approved templates and member opt-in.

## Production checklist
This is a working demo foundation, not hardened commercial software. Before public deployment, add secure password hashing (Argon2/bcrypt), role-based permissions, HTTPS, CSRF protection, audit logs, automated backups, database migrations, PostgreSQL for concurrent/cloud use, camera QR decoding, payment gateway and official WhatsApp API integration. Protect member personal data and obtain consent.
