import sqlite3
import os
import hmac
from werkzeug.security import generate_password_hash, check_password_hash

DB_NAME = "database.db"


# ==========================
# CONNECT
# ==========================
def get_connection():
    conn = sqlite3.connect(DB_NAME, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


# ==========================
# INIT DATABASE
# ==========================
def init_db():
    with get_connection() as conn:
        cursor = conn.cursor()

        # USERS
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            password TEXT,
            role TEXT DEFAULT 'customer'
        )
        """)

        # SERVICES (UNIQUE NAME)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE,
            price INTEGER,
            duration INTEGER
        )
        """)

        # WORKERS
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS workers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            specialization TEXT,
            available INTEGER DEFAULT 1
        )
        """)

        # APPOINTMENTS
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            service TEXT,
            date TEXT,
            time TEXT,
            status TEXT DEFAULT 'Pending',
            notes TEXT,
            worker_id INTEGER
        )
        """)

        # Add worker_id column if it doesn't exist (for existing databases)
        try:
            cursor.execute("ALTER TABLE appointments ADD COLUMN worker_id INTEGER")
        except sqlite3.OperationalError:
            pass  # Column already exists


# ==========================
# USERS
# ==========================
def create_user(name, email, password):
    try:
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name.strip(), email.strip().lower(), generate_password_hash(password, method="scrypt"))
            )
        return True
    except sqlite3.IntegrityError:
        return False


def get_user(email, password):
    with get_connection() as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE lower(email)=?",
            (email.strip().lower(),)
        ).fetchone()
        if not user:
            return None
        stored = user["password"] or ""
        valid = False
        if stored.startswith(("scrypt:", "pbkdf2:")):
            valid = check_password_hash(stored, password)
        else:
            # One-time migration for existing plaintext-password accounts.
            valid = hmac.compare_digest(stored, password)
            if valid:
                conn.execute(
                    "UPDATE users SET password=? WHERE id=?",
                    (generate_password_hash(password, method="scrypt"), user["id"])
                )
        return user if valid else None


# ==========================
# SERVICES
# ==========================
def add_service(name, price, duration):
    with get_connection() as conn:
        cursor = conn.cursor()

        # 🔒 HARD CHECK BEFORE INSERT
        existing = cursor.execute(
            "SELECT id FROM services WHERE name = ?",
            (name,)
        ).fetchone()

        if existing:
            return False

        cursor.execute(
            "INSERT INTO services (name, price, duration) VALUES (?, ?, ?)",
            (name, price, duration)
        )

        return True


def get_services():
    with get_connection() as conn:
        return conn.execute("SELECT * FROM services").fetchall()


def delete_service(service_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM services WHERE id=?", (service_id,))


# ==========================
# WORKERS
# ==========================
def add_worker(name, specialization):
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO workers (name, specialization) VALUES (?, ?)",
            (name, specialization)
        )
    return True


def get_workers():
    with get_connection() as conn:
        return conn.execute("SELECT * FROM workers").fetchall()


def get_available_workers():
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM workers WHERE available = 1"
        ).fetchall()


def toggle_worker_availability(worker_id):
    with get_connection() as conn:
        worker = conn.execute(
            "SELECT available FROM workers WHERE id=?", (worker_id,)
        ).fetchone()
        if worker:
            new_status = 0 if worker['available'] else 1
            conn.execute(
                "UPDATE workers SET available=? WHERE id=?",
                (new_status, worker_id)
            )


def delete_worker(worker_id):
    with get_connection() as conn:
        conn.execute("DELETE FROM workers WHERE id=?", (worker_id,))


def get_booked_slots(worker_id, date):
    """Return list of time strings that are already booked for a worker on a date."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT time FROM appointments WHERE worker_id=? AND date=?",
            (worker_id, date)
        ).fetchall()
        return [row['time'] for row in rows]


# ==========================
# APPOINTMENTS
# ==========================
def create_appointment(user_id, service, date, time, notes, worker_id=None):
    with get_connection() as conn:
        cursor = conn.cursor()

        # PREVENT DOUBLE BOOKING (per worker)
        if worker_id:
            existing = cursor.execute(
                "SELECT id FROM appointments WHERE worker_id=? AND date=? AND time=?",
                (worker_id, date, time)
            ).fetchone()
        else:
            existing = cursor.execute(
                "SELECT id FROM appointments WHERE date=? AND time=?",
                (date, time)
            ).fetchone()

        if existing:
            return False

        cursor.execute("""
            INSERT INTO appointments (user_id, service, date, time, notes, worker_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, service, date, time, notes, worker_id))

        return True


def get_user_appointments(user_id):
    with get_connection() as conn:
        return conn.execute("""
            SELECT a.*, w.name as worker_name
            FROM appointments a
            LEFT JOIN workers w ON a.worker_id = w.id
            WHERE a.user_id=?
        """, (user_id,)).fetchall()


def get_all_appointments():
    with get_connection() as conn:
        return conn.execute("""
            SELECT a.*, u.name, w.name as worker_name
            FROM appointments a
            JOIN users u ON a.user_id = u.id
            LEFT JOIN workers w ON a.worker_id = w.id
        """).fetchall()


def update_appointment_status(appt_id):
    with get_connection() as conn:
        conn.execute(
            "UPDATE appointments SET status='Completed' WHERE id=?",
            (appt_id,)
        )


# ==========================
# DASHBOARD
# ==========================
def get_dashboard_stats():
    with get_connection() as conn:
        total = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        pending = conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE status='Pending'"
        ).fetchone()[0]
        completed = conn.execute(
            "SELECT COUNT(*) FROM appointments WHERE status='Completed'"
        ).fetchone()[0]

        return total, pending, completed


def get_daily_bookings():
    with get_connection() as conn:
        data = conn.execute("""
            SELECT date, COUNT(*) as count
            FROM appointments
            GROUP BY date
            ORDER BY date
        """).fetchall()

        labels = [row['date'] for row in data]
        values = [row['count'] for row in data]

        return labels, values


def get_appointments_by_date(date):
    """Return all appointments for a specific date with user and worker names."""
    with get_connection() as conn:
        return conn.execute("""
            SELECT a.*, u.name as customer_name, w.name as worker_name
            FROM appointments a
            JOIN users u ON a.user_id = u.id
            LEFT JOIN workers w ON a.worker_id = w.id
            WHERE a.date = ?
            ORDER BY a.time
        """, (date,)).fetchall()


def get_monthly_appointment_counts(year, month):
    """Return dict of {date_string: count} for a given month."""
    with get_connection() as conn:
        date_prefix = f"{year}-{month:02d}"
        rows = conn.execute("""
            SELECT date, COUNT(*) as count
            FROM appointments
            WHERE date LIKE ?
            GROUP BY date
        """, (date_prefix + '%',)).fetchall()
        return {row['date']: row['count'] for row in rows}

def seed_services():
    with get_connection() as conn:
        cursor = conn.cursor()

        # check if any services exist
        existing = cursor.execute("SELECT COUNT(*) FROM services").fetchone()[0]

        if existing == 0:
            cursor.executemany("""
                INSERT INTO services (name, price, duration)
                VALUES (?, ?, ?)
            """, [
                ("Hair Styling", 500, 60),
                ("Facial", 800, 75),
                ("Makeup", 1500, 90),
                ("Manicure", 600, 60)
            ])

def seed_admin():
    # Never create a public, predictable administrator credential.
    email = os.environ.get("PARLOUR_ADMIN_EMAIL", "").strip().lower()
    password = os.environ.get("PARLOUR_ADMIN_PASSWORD", "")
    if not email or len(password) < 12:
        return
    with get_connection() as conn:
        # Disable the historical demo administrator credential if it still exists.
        conn.execute(
            "UPDATE users SET role='disabled', password=? WHERE lower(email)='admin@gmail.com' AND password='1234'",
            (generate_password_hash(os.urandom(32).hex(), method="scrypt"),)
        )
        existing = conn.execute("SELECT id FROM users WHERE role='admin'").fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, 'admin')",
                ("Administrator", email, generate_password_hash(password, method="scrypt"))
            )

def seed_workers():
    with get_connection() as conn:
        cursor = conn.cursor()

        existing = cursor.execute("SELECT COUNT(*) FROM workers").fetchone()[0]

        if existing == 0:
            cursor.executemany("""
                INSERT INTO workers (name, specialization)
                VALUES (?, ?)
            """, [
                ("Priya", "Hair Styling & Makeup"),
                ("Neha", "Facials & Skincare"),
                ("Arjun", "Hair Styling & Grooming")
            ])
