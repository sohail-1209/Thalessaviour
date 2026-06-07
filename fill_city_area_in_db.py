import sqlite3
import random
from datetime import datetime, timedelta

def generate_mock_data():
    conn = sqlite3.connect('blood_donation_oltp.db')
    cursor = conn.cursor()

    cursor.execute("SELECT user_id, gender FROM users")
    users = cursor.fetchall()

    # Realistic mock dictionaries
    first_names_m = ["Aditya", "Rahul", "Karthik", "Ravi", "Sanjay", "Vikram", "Tariq"]
    first_names_f = ["Priya", "Anjali", "Sneha", "Kavya", "Deepa", "Meera", "Ayesha"]
    last_names = ["Sharma", "Reddy", "Rao", "Patel", "Khan", "Iyer", "Singh"]
    
    cities_areas = {
        'Hyderabad': ['Banjara Hills', 'Jubilee Hills', 'Gachibowli', 'Madhapur', 'Kukatpally', 'Ameerpet'],
        'Secunderabad': ['Begumpet', 'Tarnaka', 'Sainikpuri', 'Marredpally']
    }
    
    preferences_freq = ["3 Months", "6 Months", "Once a Year", "Only Emergencies"]
    preferences_time = ["Morning (8AM - 12PM)", "Afternoon (12PM - 4PM)", "Evening (4PM - 8PM)"]
    transport = ["Has Own Vehicle", "Needs Transportation", "Public Transit Available"]
    
    relations = ["Father", "Mother", "Spouse", "Sibling", "Friend"]
    meds = ["None", "None", "None", "None", "Thyroxine", "Amlodipine", "Metformin"]

    for (user_id, gender) in users:
        # Profile Data
        f_name_list = first_names_m if gender == 'Male' else first_names_f
        first_name = random.choice(f_name_list)
        last_name = random.choice(last_names)
        phone = f"+91 {random.randint(9000000000, 9999999999)}"
        city = random.choice(list(cities_areas.keys()))
        area = random.choice(cities_areas[city])
        score = round(random.uniform(40.0, 99.9), 1)

        # Update Users table
        cursor.execute('''
            UPDATE users SET first_name=?, last_name=?, phone_number=?, city=?, area=?, reliability_score=? WHERE user_id=?
        ''', (first_name, last_name, phone, city, area, score, user_id))

        # Insert Preferences
        cursor.execute('''
            INSERT INTO user_preferences (user_id, preferred_frequency, preferred_time, transportation_mode)
            VALUES (?, ?, ?, ?)
        ''', (user_id, random.choice(preferences_freq), random.choice(preferences_time), random.choice(transport)))

        # Insert Health Profile
        weight = round(random.uniform(55.0, 95.0), 1)
        has_chronic = random.choice([True, False, False, False]) # 25% chance
        chronic_details = "Mild Asthma" if has_chronic else None
        
        # Random tattoo date in the past 5 years or None
        tattoo_date = None
        if random.random() > 0.8:
            days_ago = random.randint(30, 1800)
            tattoo_date = (datetime.now() - timedelta(days=days_ago)).strftime('%Y-%m-%d')
            
        current_med = random.choice(meds)

        cursor.execute('''
            INSERT INTO user_health_profiles (user_id, weight_kg, has_chronic_conditions, chronic_condition_details, last_tattoo_date, current_medications)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (user_id, weight, has_chronic, chronic_details, tattoo_date, current_med))

        # Insert Emergency Contacts
        e_contact_name = f"{random.choice(first_names_m + first_names_f)} {last_name}"
        e_phone = f"+91 {random.randint(9000000000, 9999999999)}"
        cursor.execute('''
            INSERT INTO emergency_contacts (user_id, contact_name, relationship, contact_phone)
            VALUES (?, ?, ?, ?)
        ''', (user_id, e_contact_name, random.choice(relations), e_phone))

    conn.commit()
    print(f"Mock form data populated for {len(users)} users.")
    conn.close()

if __name__ == "__main__":
    generate_mock_data()