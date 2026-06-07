import sqlite3

def create_schema():
    conn = sqlite3.connect('blood_donation_oltp.db')
    cursor = conn.cursor()

    # 1. Core Users Table (CSV + Basic Profile Form)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        first_name TEXT,
        last_name TEXT,
        phone_number TEXT,
        city TEXT,
        area TEXT,
        reliability_score REAL,
        role TEXT,
        role_status BOOLEAN,
        blood_group TEXT,
        gender TEXT,
        latitude REAL,
        longitude REAL,
        registration_date DATETIME,
        donor_type TEXT,
        status TEXT,
        user_donation_active_status TEXT,
        inactive_trigger_comment TEXT
    )
    ''')

    # 2. User Preferences (Form Part 1)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_preferences (
        user_id TEXT PRIMARY KEY,
        preferred_frequency TEXT,
        preferred_time TEXT,
        transportation_mode TEXT,
        FOREIGN KEY (user_id) REFERENCES users (user_id)
    )
    ''')

    # 3. User Health Profile (Form Part 2)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_health_profiles (
        user_id TEXT PRIMARY KEY,
        weight_kg REAL,
        has_chronic_conditions BOOLEAN,
        chronic_condition_details TEXT,
        last_tattoo_date DATE,
        current_medications TEXT,
        FOREIGN KEY (user_id) REFERENCES users (user_id)
    )
    ''')

    # 4. Emergency Contacts (Form Part 3)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS emergency_contacts (
        user_id TEXT PRIMARY KEY,
        contact_name TEXT,
        relationship TEXT,
        contact_phone TEXT,
        FOREIGN KEY (user_id) REFERENCES users (user_id)
    )
    ''')

    # 5. Legacy Stats & Bridges (From CSV)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_donation_stats (
        user_id TEXT PRIMARY KEY,
        last_contacted_date DATE,
        last_donation_date DATE,
        next_eligible_date DATE,
        donations_till_date REAL,
        eligibility_status TEXT,
        cycle_of_donations INTEGER,
        total_calls INTEGER,
        donated_earlier BOOLEAN,
        calls_to_donations_ratio REAL,
        FOREIGN KEY (user_id) REFERENCES users (user_id)
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS bridges (
        bridge_id TEXT PRIMARY KEY,
        bridge_status BOOLEAN,
        bridge_gender TEXT,
        bridge_blood_group TEXT,
        quantity_required REAL,
        last_transfusion_date DATE,
        expected_next_transfusion_date DATE,
        status_of_bridge BOOLEAN,
        frequency_in_days INTEGER
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_bridges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT,
        bridge_id TEXT,
        last_bridge_donation_date DATE,
        FOREIGN KEY (user_id) REFERENCES users (user_id),
        FOREIGN KEY (bridge_id) REFERENCES bridges (bridge_id)
    )
    ''')

    conn.commit()
    print("OLTP Schema successfully created.")
    conn.close()

if __name__ == "__main__":
    create_schema()