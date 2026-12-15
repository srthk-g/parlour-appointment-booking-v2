# Parlour Appointment Booking System — Version 2

An enhanced Flask and SQLite beauty parlour booking application with customer appointments, service management, staff availability and administrative workflows.

## Features
- Customer registration and login
- Service catalogue and appointment booking
- Worker/staff directory with specializations
- Appointment assignment and management
- Admin dashboard and service administration
- Seeded sample services and workers

## Technology Stack
- Python and Flask
- SQLite
- HTML, CSS, JavaScript and Jinja templates
- Werkzeug password hashing

## Demo Login

There is **no fixed public demo username/password** in the current version.

- **Customer:** Register through the application's Sign Up page.
- **Administrator:** Provision an administrator using the private environment variables `PARLOUR_ADMIN_EMAIL` and `PARLOUR_ADMIN_PASSWORD`. The password must be at least 12 characters.
- **Workers:** The seed process adds sample worker profiles (Priya, Neha and Arjun). These are service/staff records, not login accounts.
- **Historical demo account:** `admin@gmail.com` / `1234` is a retired legacy credential and is explicitly disabled by the current seed logic. Do not use it.

Keep administrator credentials private; do not add them to this README or commit them to Git.

## Run Locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

## Environment Variables
- `SECRET_KEY`: Strong Flask secret; required in production.
- `PARLOUR_ADMIN_EMAIL`: Email used to provision the administrator account.
- `PARLOUR_ADMIN_PASSWORD`: Unique administrator password (minimum 12 characters).

## Security Notes
This is an educational booking prototype. Use fictional customer data and test appointments only.
