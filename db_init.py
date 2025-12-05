import sqlite3
DB_NAME = 'hospital.db'
def set_connection():
    return sqlite3.connect(DB_NAME,timeout=10,check_same_thread=False)
def init_db():
    conn = set_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            specialization TEXT,
            phone TEXT,
            email TEXT UNIQUE,
            is_blacklisted INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            phone TEXT,
            address TEXT,
            is_blacklisted INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES patients(id),
            FOREIGN KEY (doctor_id) REFERENCES doctors(id)
        )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS treatments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        appointment_id INTEGER NOT NULL,
        diagnosis TEXT,
        prescription TEXT,
        medicines TEXT,
        notes TEXT,
        FOREIGN KEY (appointment_id) REFERENCES appointments(id)
        )
    ''')
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS doctor_availability (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doctor_id INTEGER NOT NULL,
        date TEXT NOT NULL,          -- 'YYYY-MM-DD'
        slot TEXT NOT NULL,          -- 'morning' or 'evening'
        is_available INTEGER NOT NULL DEFAULT 0,
        UNIQUE(doctor_id, date, slot),
        FOREIGN KEY (doctor_id) REFERENCES doctors(id)
    )
    ''')

    

    cursor.execute('SELECT * FROM users WHERE username = ?',('Admin',))
    admin = cursor.fetchone()
    if not admin:
        cursor.execute('''
        INSERT INTO users(username,password,role)
                       VALUES(?,?,?)''',('Admin','Admin123','admin'))
    conn.commit()
    conn.close()

