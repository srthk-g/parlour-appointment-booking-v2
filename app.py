from flask import Flask, render_template, request, redirect, session, flash, jsonify
from models.db import *

import os
from datetime import timedelta

app = Flask(__name__)
_secret_key = os.environ.get("SECRET_KEY")
if not _secret_key and os.environ.get("FLASK_ENV") == "production":
    raise RuntimeError("Set SECRET_KEY in the production environment.")
app.secret_key = _secret_key or os.urandom(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)

# INIT DATABASE
init_db()
seed_services()  
seed_admin() 
seed_workers()


# ==========================
# HOME
# ==========================
@app.route('/')
def home():
    return render_template('index.html')


# ==========================
# REGISTER
# ==========================
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm = request.form['confirm_password']

        if password != confirm:
            flash("Passwords do not match", "danger")
            return redirect('/register')

        try:
            create_user(name, email, password)
            flash("Account created successfully!", "success")
            return redirect('/login')
        except:
            flash("User already exists", "danger")
            return redirect('/register')

    return render_template('register.html')


# ==========================
# LOGIN
# ==========================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = get_user(email, password)

        if user:
            session.clear()
            session.permanent = True
            session['user_id'] = user['id']
            session['role'] = user['role']
            session['name'] = user['name']

            if user['role'] == 'admin':
                return redirect('/dashboard')
            else:
                return redirect('/')
        else:
            flash("Incorrect email or password", "danger")

    return render_template('login.html')


# ==========================
# LOGOUT
# ==========================
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ==========================
# SERVICES (USER VIEW)
# ==========================
@app.route('/services')
def services():
    services = get_services()
    return render_template('services.html', services=services)


# ==========================
# BOOK APPOINTMENT
# ==========================
@app.route('/book', methods=['GET', 'POST'])
def book():
    if 'user_id' not in session:
        return redirect('/login')

    services = get_services()
    workers = get_available_workers()

    if request.method == 'POST':
        service = request.form['service']
        date = request.form['date']
        time = request.form['time']
        notes = request.form['notes']
        worker_id = request.form.get('worker_id')

        if worker_id:
            worker_id = int(worker_id)

        success = create_appointment(
            session['user_id'], service, date, time, notes, worker_id
        )

        if not success:
            flash("Slot already booked for this stylist!", "danger")
            return redirect('/book')

        flash("Appointment booked successfully!", "success")
        return redirect('/my_appointments')

    # Get pre-selected service from query param
    selected_service = request.args.get('service', '')

    return render_template('book.html', services=services, workers=workers, selected_service=selected_service)


# ==========================
# API: BOOKED SLOTS
# ==========================
@app.route('/api/booked_slots')
def api_booked_slots():
    worker_id = request.args.get('worker_id')
    date = request.args.get('date')

    if not worker_id or not date:
        return jsonify([])

    slots = get_booked_slots(int(worker_id), date)
    return jsonify(slots)


# ==========================
# MY APPOINTMENTS
# ==========================
@app.route('/my_appointments')
def my_appointments():
    if 'user_id' not in session:
        return redirect('/login')

    appointments = get_user_appointments(session['user_id'])
    return render_template('my_appointments.html', appointments=appointments)


# ==========================
# ADMIN DASHBOARD
# ==========================
@app.route('/dashboard')
def dashboard():
    if session.get('role') != 'admin':
        return redirect('/')

    total, pending, completed = get_dashboard_stats()
    labels, values = get_daily_bookings()

    # Get current month's appointment counts for calendar
    from datetime import datetime
    now = datetime.now()
    monthly_counts = get_monthly_appointment_counts(now.year, now.month)

    return render_template(
        'dashboard.html',
        total_bookings=total,
        pending_count=pending,
        completed_count=completed,
        labels=labels,
        values=values,
        monthly_counts=monthly_counts,
        current_year=now.year,
        current_month=now.month
    )


# ==========================
# API: APPOINTMENTS BY DATE
# ==========================
@app.route('/api/appointments_by_date')
def api_appointments_by_date():
    if session.get('role') != 'admin':
        return jsonify([]), 403

    date = request.args.get('date')
    if not date:
        return jsonify([])

    appointments = get_appointments_by_date(date)
    result = []
    for appt in appointments:
        result.append({
            'id': appt['id'],
            'customer_name': appt['customer_name'],
            'service': appt['service'],
            'time': appt['time'],
            'status': appt['status'],
            'worker_name': appt['worker_name'] or 'N/A',
            'notes': appt['notes'] or ''
        })
    return jsonify(result)


# ==========================
# API: MONTHLY COUNTS
# ==========================
@app.route('/api/monthly_counts')
def api_monthly_counts():
    if session.get('role') != 'admin':
        return jsonify({}), 403

    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)

    if not year or not month:
        return jsonify({})

    counts = get_monthly_appointment_counts(year, month)
    return jsonify(counts)

# ==========================
# MANAGE APPOINTMENTS
# ==========================
@app.route('/manage_appointments')
def manage_appointments():
    if session.get('role') != 'admin':
        return redirect('/')

    appointments = get_all_appointments()
    return render_template('manage_appointments.html', appointments=appointments)


@app.route('/update_status/<int:id>', methods=['POST'])
def update_status(id):
    if session.get('role') != 'admin':
        return redirect('/login')
    update_appointment_status(id)
    return redirect('/manage_appointments')

# ==========================
# MANAGE SERVICES
# ==========================
@app.route('/manage_services')
def manage_services():
    if session.get('role') != 'admin':
        return redirect('/')

    services = get_services()
    return render_template('manage_services.html', services=services)


@app.route('/add_service', methods=['POST'])
def add_service_route():
    if session.get('role') != 'admin':
        return redirect('/login')
    name = request.form['name']
    price = request.form['price']
    duration = request.form['duration']

    add_service(name, price, duration)
    flash("Service added successfully", "success")

    return redirect('/manage_services')


@app.route('/delete_service/<int:id>', methods=['POST'])
def delete_service_route(id):
    if session.get('role') != 'admin':
        return redirect('/login')
    delete_service(id)
    flash("Service deleted", "danger")

    return redirect('/manage_services')


# ==========================
# MANAGE WORKERS
# ==========================
@app.route('/manage_workers')
def manage_workers():
    if session.get('role') != 'admin':
        return redirect('/')

    workers = get_workers()
    return render_template('manage_workers.html', workers=workers)


@app.route('/add_worker', methods=['POST'])
def add_worker_route():
    if session.get('role') != 'admin':
        return redirect('/')

    name = request.form['name']
    specialization = request.form['specialization']

    add_worker(name, specialization)
    flash("Worker added successfully", "success")

    return redirect('/manage_workers')


@app.route('/toggle_worker/<int:id>', methods=['POST'])
def toggle_worker_route(id):
    if session.get('role') != 'admin':
        return redirect('/')

    toggle_worker_availability(id)
    return redirect('/manage_workers')


@app.route('/delete_worker/<int:id>', methods=['POST'])
def delete_worker_route(id):
    if session.get('role') != 'admin':
        return redirect('/')

    delete_worker(id)
    flash("Worker deleted", "danger")

    return redirect('/manage_workers')


# ==========================
# RUN APP
# ==========================
if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')
