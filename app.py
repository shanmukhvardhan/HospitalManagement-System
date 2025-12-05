from flask import Flask, render_template, request, redirect, url_for,session
from db_init import init_db, set_connection
from datetime import datetime,timedelta,date
from sqlite3 import IntegrityError
from flask  import flash

app = Flask(__name__)

@app.route('/')
def home():
    return render_template('index.html')


def add_user(username, password, role):
    conn = set_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users(username,password,role) VALUES(?,?,?)",
            (username, password, role)
        )
        user_id = cursor.lastrowid
        conn.commit()
        return user_id
    finally:
        conn.close()

    


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        phone    = request.form['phone']
        name     = request.form['name']
        address  = request.form['address']
        role     = 'patient'

        try:
            user_id = add_user(username, password, role)  
        except IntegrityError:
            flash('Username already exists. Please choose another one.', 'danger')
            
            return render_template('register.html',
                                   username=username,
                                   phone=phone,
                                   name=name,
                                   address=address)

        conn = set_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO patients (user_id, name, phone, address) VALUES (?, ?, ?, ?)",
            (user_id, name, phone, address)
        )
        conn.commit()
        conn.close()

        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


app.secret_key = "some key"

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']

        conn = set_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, password, role FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        conn.close()

        if not user or user[2] != password:
            flash('Invalid username or password.', 'danger')
            return render_template('login.html', username=username)

        session['userid'] = user[0]
        session['username'] = user[1]
        session['role'] = user[3]

        if user[3] == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif user[3] == 'doctor':
            return redirect(url_for('doctor_dashboard'))
        else:
            return redirect(url_for('patient_dashboard'))

    return render_template('login.html')


@app.route('/admin/dashboard')
def admin_dashboard():
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    q = request.args.get('q', '').strip()

    conn = set_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT COUNT(*) FROM doctors')
    doc_count = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM patients')
    pat_count = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM appointments')
    app_count = cursor.fetchone()[0]

    if q:
        like = f"%{q}%"
        
        cursor.execute("""
            SELECT d.id, d.name, d.specialization, d.phone, d.email, u.username, d.is_blacklisted
            FROM doctors d
            JOIN users u ON d.user_id = u.id
            WHERE d.name LIKE ? OR d.specialization LIKE ? OR d.email LIKE ? OR u.username LIKE ?
            ORDER BY d.name
        """, (like, like, like, like))
        doctors = cursor.fetchall()

        
        cursor.execute("""
            SELECT id, name, phone, address, is_blacklisted
            FROM patients
            WHERE name LIKE ? OR phone LIKE ? OR address LIKE ?
            ORDER BY name
        """, (like, like, like))
        patients = cursor.fetchall()
    else:
        cursor.execute("""
            SELECT d.id, d.name, d.specialization, d.phone, d.email, u.username, d.is_blacklisted
            FROM doctors d
            JOIN users u ON d.user_id = u.id
            ORDER BY d.name
        """)
        doctors = cursor.fetchall()

        cursor.execute("""
            SELECT id, name, phone, address, is_blacklisted
            FROM patients
            ORDER BY name
        """)
        patients = cursor.fetchall()

    cursor.execute("""
        SELECT a.id,
               p.id   AS patient_id,
               p.name AS patient_name,
               d.name AS doctor_name,
               d.specialization,
               a.date,
               a.time,
               a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d  ON a.doctor_id  = d.id
        ORDER BY a.date, a.time
    """)
    appointments = cursor.fetchall()

    conn.close()
    return render_template(
        'admin_dashboard.html',
        doctor_count=doc_count,
        patient_count=pat_count,
        appointment_count=app_count,
        username=session['username'],
        doctors=doctors,
        patients=patients,
        appointments=appointments
    )



@app.route('/admin/add_doctor', methods=['GET', 'POST'])
def add_doctor():
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        name = request.form['name']
        specialization = request.form['specialization']
        phone = request.form['phone']
        email = request.form['email'].strip()

        conn = set_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('''
                INSERT INTO users (username, password, role)
                VALUES (?, ?, ?)
            ''', (username, password, 'doctor'))
            user_id = cursor.lastrowid

            cursor.execute('''
                INSERT INTO doctors (user_id, name, specialization, phone, email)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, name, specialization, phone, email))

            conn.commit()
        except IntegrityError as e:
            conn.rollback()
            conn.close()
            if 'UNIQUE constraint failed: users.username' in str(e):
                flash('Username already exists. Please choose another.', 'danger')
            elif 'UNIQUE constraint failed: doctors.email' in str(e):
                flash('Email address already exists. Please choose another.', 'danger')
            else:
                flash('An error occurred while adding the doctor.', 'danger')

            return render_template('add_doctor.html', username=username, email=email, name=name,
                                   specialization=specialization, phone=phone)

        conn.close()
        flash('Doctor added successfully.', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('add_doctor.html')


@app.route('/admin/doctor/<int:doctor_id>/edit', methods=['GET', 'POST'])
def edit_doctor(doctor_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))
    conn = set_connection()
    cursor = conn.cursor()
    if request.method == 'POST':
        name = request.form['name']
        specialization = request.form['specialization']
        phone = request.form['phone']
        email = request.form['email']

        cursor.execute("""
            UPDATE doctors
            SET name = ?, specialization = ?, phone = ?, email = ?
            WHERE id = ?
        """, (name, specialization, phone, email, doctor_id))

        conn.commit()
        conn.close()
        return redirect(url_for('admin_dashboard'))

    cursor.execute("SELECT id, name, specialization, phone, email FROM doctors WHERE id = ?", (doctor_id,))
    doctor = cursor.fetchone()
    conn.close()

    return render_template('edit_doctor.html', doctor=doctor)

@app.route('/admin/doctor/<int:doctor_id>/delete')
def delete_doctor(doctor_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM doctors WHERE id = ?", (doctor_id,))
    row = cursor.fetchone()
    if row:
        user_id = row[0]
        cursor.execute("DELETE FROM doctors WHERE id = ?", (doctor_id,))
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))

    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/patient/<int:patient_id>/history')
def admin_patient_history(patient_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM patients WHERE id = ?", (patient_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return "Patient not found"
    patient_name = row[0]
    cursor.execute("""
        SELECT a.id,
               a.date,
               a.time,
               d.name AS doctor_name,
               d.specialization,
               t.diagnosis,
               t.prescription,
               t.medicines
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        LEFT JOIN treatments t ON t.appointment_id = a.id
        WHERE a.patient_id = ?
          AND a.status = 'Completed'
        ORDER BY a.date, a.time
    """, (patient_id,))
    visits = cursor.fetchall()
    conn.close()

    return render_template(
        'patient_history.html',         
        patient_name=patient_name,
        visits=visits,
        role=session.get('role')
    )

@app.route('/admin/doctor/<int:doctor_id>/blacklist')
def blacklist_doctor(doctor_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT is_blacklisted FROM doctors WHERE id = ?", (doctor_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return "Doctor not found"

    new_value = 0 if row[0] == 1 else 1
    cursor.execute("UPDATE doctors SET is_blacklisted = ? WHERE id = ?", (new_value, doctor_id))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/patient/<int:patient_id>/blacklist')
def admin_blacklist_patient(patient_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT is_blacklisted FROM patients WHERE id = ?", (patient_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return "Patient not found"

    new_value = 0 if row[0] == 1 else 1
    cursor.execute("UPDATE patients SET is_blacklisted = ? WHERE id = ?", (new_value, patient_id))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/doctor/dashboard')
def doctor_dashboard():
    if 'role' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))

    user_id = session['userid']
    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, specialization FROM doctors WHERE user_id = ?", (user_id,))
    doctor = cursor.fetchone()
    if not doctor:
        conn.close()
        return "Doctor profile not found"

    doctor_id = doctor[0]
    doctor_name = doctor[1]
    specialization = doctor[2]

    
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M")

    
    cursor.execute("""
        SELECT a.id,
               p.id   AS patient_id,
               p.name AS patient_name,
               a.date,
               a.time,
               a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        WHERE a.doctor_id = ?
          AND (
                a.date > ?
             OR (a.date = ? AND a.time >= ?)
          )
          AND a.status = 'Booked'
        ORDER BY a.date, a.time
    """, (doctor_id, today, today, current_time))
    upcoming_appointments = cursor.fetchall()



    cursor.execute("""
    SELECT DISTINCT p.id, p.name
    FROM appointments a
    JOIN patients p ON a.patient_id = p.id
    WHERE a.doctor_id = ?
      AND a.status = 'Completed'
    ORDER BY p.name
""", (doctor_id,))
    assigned_patients = cursor.fetchall()

    
    return render_template(
        'doctor_dashboard.html',
        doctor_name=doctor_name,
        specialization=specialization,
        upcoming_appointments=upcoming_appointments,
        assigned_patients=assigned_patients
    )

@app.route('/doctor/appointment/<int:appointment_id>/complete')
def complete_appointment(appointment_id):
    if 'role' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE appointments SET status = 'Completed' WHERE id = ?", (appointment_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('doctor_dashboard'))


@app.route('/doctor/appointment/<int:appointment_id>/cancel')
def cancel_appointment(appointment_id):
    if 'role' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE appointments SET status = 'Cancelled' WHERE id = ?", (appointment_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('doctor_dashboard'))

@app.route('/doctor/appointment/<int:appointment_id>/treatment', methods=['GET', 'POST'])
def edit_treatment(appointment_id):
    if 'role' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT diagnosis, prescription, medicines, notes
        FROM treatments
        WHERE appointment_id = ?
    """, (appointment_id,))
    treatment = cursor.fetchone()

    if request.method == 'POST':
        diagnosis    = request.form['diagnosis']
        prescription = request.form['prescription']
        medicines    = request.form['medicines']
        notes        = request.form['notes']

        if treatment:
            cursor.execute("""
                UPDATE treatments
                SET diagnosis = ?, prescription = ?, medicines = ?, notes = ?
                WHERE appointment_id = ?
            """, (diagnosis, prescription, medicines, notes, appointment_id))
        else:
            cursor.execute("""
                INSERT INTO treatments (appointment_id, diagnosis, prescription, medicines, notes)
                VALUES (?, ?, ?, ?, ?)
            """, (appointment_id, diagnosis, prescription, medicines, notes))

        conn.commit()
        conn.close()
        return redirect(url_for('doctor_dashboard'))

    conn.close()
    return render_template('edit_treatment.html',
                           treatment=treatment,
                           appointment_id=appointment_id)

@app.route('/doctor/patient/<int:patient_id>/history')
def doctor_patient_history(patient_id):
    if 'role' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))
    user_id = session['userid']
    conn = set_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM doctors WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return "Doctor profile not found"
    doctor_id = row[0]

    cursor.execute("SELECT name FROM patients WHERE id = ?", (patient_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return "Patient not found"

    patient_name = row[0]

    cursor.execute("""
        SELECT a.id,
               a.date,
               a.time,
               d.name AS doctor_name,
               d.specialization,
               t.diagnosis,
               t.prescription,
               t.medicines
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        LEFT JOIN treatments t ON t.appointment_id = a.id
        WHERE a.patient_id = ?
          AND a.doctor_id = ?
          AND a.status = 'Completed'
        ORDER BY a.date, a.time
    """, (patient_id, doctor_id))
    visits = cursor.fetchall()
    conn.close()

    return render_template(
        'patient_history.html',  
        patient_name=patient_name,
        visits=visits,
        role=session.get('role')
    )

@app.route('/doctor/availability', methods=['GET', 'POST'])
def doctor_availability():
    if 'role' not in session or session['role'] != 'doctor':
        return redirect(url_for('login'))

    user_id = session['userid']
    conn = set_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM doctors WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return "Doctor profile not found"
    doctor_id = row[0]

    today = date.today()
    days_list = [today + timedelta(days=i) for i in range(1,8)]

    if request.method == 'POST':
        selected = request.form.getlist('slots') 

        for d in days_list:
            ds = d.strftime("%Y-%m-%d")
            for slot in ['morning', 'evening']:
                key = f"{ds}_{slot}"
                is_avail = 1 if key in selected else 0
                cursor.execute("""
                    INSERT INTO doctor_availability (doctor_id, date, slot, is_available)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(doctor_id, date, slot)
                    DO UPDATE SET is_available = excluded.is_available
                """, (doctor_id, ds, slot, is_avail))
        conn.commit()

    cursor.execute("""
        SELECT date, slot, is_available
        FROM doctor_availability
        WHERE doctor_id = ?
    """, (doctor_id,))
    rows = {(r[0], r[1]): r[2] for r in cursor.fetchall()}

    days = []
    for d in days_list:
        ds = d.strftime("%Y-%m-%d")
        days.append({
            'date': ds,
            'display_date': d.strftime("%d/%m/%Y"),
            'morning': rows.get((ds, 'morning'), 0) == 1,
            'evening': rows.get((ds, 'evening'), 0) == 1,
        })

    conn.close()
    return render_template('doctor_availability.html', days=days)

    


@app.route('/patient/dashboard')
def patient_dashboard():
    if 'role' not in session or session['role']!='patient':
        return redirect(url_for('login'))
    user_id = session['userid']
    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM patients WHERE user_id = ?", (user_id,))
    patient = cursor.fetchone()
    if not patient:
        conn.close()
        return "Patient profile not found"

    patient_id = patient[0]
    patient_name = patient[1]

    cursor.execute("""
        SELECT a.id, d.name, d.specialization, a.date, a.time, a.status
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        WHERE a.patient_id = ?
        ORDER BY a.date, a.time
    """, (patient_id,))
    appointments = cursor.fetchall()
    conn.close()
    return render_template('patient_dashboard.html',
                           patient_name=patient_name,
                           appointments=appointments)

@app.route('/patient/book', methods=['GET', 'POST'])
def book_appointment():
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, specialization
        FROM doctors
        WHERE is_blacklisted = 0
        ORDER BY name
    """)
    doctors = cursor.fetchall()

    if request.method == 'POST':
        doctor_id = request.form['doctor_id']
        date      = request.form['date']
        time      = request.form['time']

        user_id = session['userid']
        cursor.execute("SELECT id FROM patients WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        if not row:
            conn.close()
            return "Patient profile not found"

        patient_id = row[0]

        cursor.execute("""
            SELECT COUNT(*) FROM appointments
            WHERE doctor_id = ? AND date = ? AND time = ? AND status != 'Cancelled'
        """, (doctor_id, date, time))
        exists = cursor.fetchone()[0]

        if exists:
            conn.close()
            return "Slot already booked for this doctor. Please choose another time."

        cursor.execute("""
            INSERT INTO appointments (patient_id, doctor_id, date, time, status)
            VALUES (?, ?, ?, ?, 'Booked')
        """, (patient_id, doctor_id, date, time))

        conn.commit()
        conn.close()
        return redirect(url_for('patient_dashboard'))

    conn.close()
    return render_template('book_appointment.html', doctors=doctors)

@app.route('/patient/history')
def patient_history():
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))

    user_id = session['userid']
    conn = set_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT id, name FROM patients WHERE user_id = ?", (user_id,))
    patient = cursor.fetchone()
    if not patient:
        conn.close()
        return "Patient profile not found"

    patient_id = patient[0]
    patient_name = patient[1]

    cursor.execute("""
        SELECT a.id,
               a.date,
               a.time,
               d.name AS doctor_name,
               d.specialization,
               t.diagnosis,
               t.prescription,
               t.medicines
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        LEFT JOIN treatments t ON t.appointment_id = a.id
        WHERE a.patient_id = ? AND a.status = 'Completed'
        ORDER BY a.date, a.time
    """, (patient_id,))
    visits = cursor.fetchall()
    conn.close()

    return render_template('patient_history.html',
                           patient_name=patient_name,
                           visits=visits,role=session.get('role'))

@app.route('/patient/appointment/<int:appointment_id>/cancel')
def cancel_appointment_patient(appointment_id):
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE appointments SET status = 'Cancelled' WHERE id = ?", (appointment_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('patient_dashboard'))

@app.route('/patient/department/<department>')
def patient_department(department):
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, specialization, phone, email
        FROM doctors
        WHERE specialization = ? AND is_blacklisted = 0
        ORDER BY name
    """, (department,))
    doctors = cursor.fetchall()
    conn.close()

    return render_template('patient_department.html',
                           department=department,
                           doctors=doctors)

@app.route('/patient/doctor/<int:doctor_id>')
def patient_doctor_details(doctor_id):
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name, specialization, phone, email
        FROM doctors
        WHERE id = ? AND is_blacklisted = 0
    """, (doctor_id,))
    doctor = cursor.fetchone()
    conn.close()
    if not doctor:
        return "Doctor not found"

    return render_template('patient_doctor_details.html',
                           doctor_id=doctor_id,
                           doctor=doctor)


@app.route('/patient/doctor/<int:doctor_id>/availability', methods=['GET', 'POST'])
def patient_check_availability(doctor_id):
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))

    
    user_id = session['userid']
    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM patients WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return "Patient profile not found"
    patient_id = row[0]

    today = date.today()
    days_list = [today + timedelta(days=i) for i in range(1, 8)]

    if request.method == 'POST':
        chosen = request.form.get('slot')  
        if not chosen:
            conn.close()
            return redirect(url_for('patient_check_availability', doctor_id=doctor_id))

        ds, slot = chosen.split('_', 1)
        
        time_value = '09:00' if slot == 'morning' else '17:00'

        
        cursor.execute("""
            SELECT COUNT(*) FROM appointments
            WHERE doctor_id = ? AND date = ? AND time = ? AND status != 'Cancelled'
        """, (doctor_id, ds, time_value))
        conflict_count = cursor.fetchone()[0]
        if conflict_count > 0:
            flash("Sorry, this slot is already booked. Please choose another.", "danger")
            conn.close()
            return redirect(url_for('patient_check_availability', doctor_id=doctor_id))

        
        cursor.execute("""
            INSERT INTO appointments (patient_id, doctor_id, date, time, status)
            VALUES (?, ?, ?, ?, 'Booked')
        """, (patient_id, doctor_id, ds, time_value))
        conn.commit()
        conn.close()
        return redirect(url_for('patient_dashboard'))

    
    cursor.execute("""
        SELECT date, slot, is_available
        FROM doctor_availability
        WHERE doctor_id = ?
    """, (doctor_id,))
    rows = {(r[0], r[1]): r[2] for r in cursor.fetchall()}

    days = []
    for d in days_list:
        ds = d.strftime("%Y-%m-%d")
        days.append({
            'date': ds,
            'display_date': d.strftime("%d/%m/%Y"),
            'morning': rows.get((ds, 'morning'), 0) == 1,
            'evening': rows.get((ds, 'evening'), 0) == 1,
        })

    
    cursor.execute("SELECT name, specialization FROM doctors WHERE id = ?", (doctor_id,))
    dr = cursor.fetchone()
    doctor_name = dr[0] if dr else "Doctor"
    department = dr[1] if dr else ""

    conn.close()

    return render_template(
        'patient_doctor_availability.html',
        doctor_id=doctor_id,
        doctor_name=doctor_name,
        days=days,
        department=department
    )


@app.route('/patient/profile/edit', methods=['GET', 'POST'])
def edit_patient_profile():
    if 'role' not in session or session['role'] != 'patient':
        return redirect(url_for('login'))

    user_id = session['userid']
    conn = set_connection()
    cursor = conn.cursor()

    
    cursor.execute("SELECT id, name, phone, address FROM patients WHERE user_id = ?", (user_id,))
    patient = cursor.fetchone()
    if not patient:
        conn.close()
        return "Patient profile not found"
    patient_id = patient[0]

    if request.method == 'POST':
        name = request.form['name']
        phone = request.form['phone']
        address = request.form['address']

        cursor.execute("""
            UPDATE patients SET name = ?, phone = ?, address = ?
            WHERE id = ?
        """, (name, phone, address, patient_id))
        conn.commit()
        conn.close()

        flash("Profile updated successfully!", "success")
        return redirect(url_for('patient_dashboard'))

    conn.close()
    return render_template('edit_patient_profile.html',
                           patient=patient)


@app.route('/admin/patient/<int:patient_id>/edit', methods=['GET', 'POST'])
def admin_edit_patient(patient_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()

    if request.method == 'POST':
        name    = request.form['name']
        phone   = request.form['phone']
        address = request.form['address']

        cursor.execute("""
            UPDATE patients
            SET name = ?, phone = ?, address = ?
            WHERE id = ?
        """, (name, phone, address, patient_id))
        conn.commit()
        conn.close()
        return redirect(url_for('admin_dashboard'))

    
    cursor.execute("SELECT id, name, phone, address FROM patients WHERE id = ?", (patient_id,))
    patient = cursor.fetchone()
    conn.close()
    if not patient:
        return "Patient not found"

    return render_template('edit_patient.html', patient=patient)

@app.route('/admin/patient/<int:patient_id>/delete')
def admin_delete_patient(patient_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = set_connection()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM patients WHERE id = ?", (patient_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_dashboard'))


if __name__ == '__main__':
    init_db()
    app.run(debug=True)