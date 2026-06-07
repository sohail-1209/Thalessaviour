import sqlite3
import cohere
import uuid
from datetime import datetime, timedelta
import sys

# Cohere API Key provided by user
COHERE_API_KEY = ""
COHERE_MODEL = "command-a-plus-05-2026"

def get_eligible_donors(blood_group):
    """
    Fetch donors matching the blood group and who are eligible.
    """
    try:
        conn = sqlite3.connect('blood_donation_oltp.db')
        cursor = conn.cursor()
        
        three_months_ago = (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')
        
        query = """
        SELECT 
            u.user_id, 
            u.first_name, 
            u.last_name, 
            u.blood_group, 
            u.city, 
            u.area, 
            u.reliability_score, 
            s.last_donation_date
        FROM users u
        JOIN user_donation_stats s ON u.user_id = s.user_id
        WHERE u.blood_group = ?
        AND (s.last_donation_date IS NULL OR s.last_donation_date <= ?)
        AND u.status = 'active'
        """
        
        cursor.execute(query, (blood_group, three_months_ago))
        rows = cursor.fetchall()
        
        donors = []
        for row in rows:
            donors.append({
                "id": row[0],
                "name": f"{row[1]} {row[2]}",
                "blood_group": row[3],
                "city": row[4],
                "area": row[5],
                "reliability": row[6],
                "last_donation": row[7] if row[7] else "Never"
            })
            
        conn.close()
        return donors
    except Exception as e:
        print(f"Error accessing database: {e}")
        return []

def rank_donors_heuristically(donors, target_city, target_area):
    """
    Perform a preliminary ranking based on proximity and reliability.
    """
    for donor in donors:
        score = donor['reliability']
        if donor['city'].lower() == target_city.lower():
            score += 1000
            if donor['area'].lower() == target_area.lower():
                score += 500
        donor['internal_score'] = score
        
    ranked = sorted(donors, key=lambda x: x['internal_score'], reverse=True)
    return ranked

def create_bridge_in_db(patient_details, selected_donors):
    """
    Create a new bridge record and link the selected donors.
    """
    try:
        conn = sqlite3.connect('blood_donation_oltp.db')
        cursor = conn.cursor()
        
        # Generate a unique bridge ID
        bridge_id = uuid.uuid4().hex
        
        # Insert into bridges table
        # Defaulting some values as they aren't provided in the basic 'patient details'
        cursor.execute("""
            INSERT INTO bridges (
                bridge_id, bridge_status, bridge_gender, bridge_blood_group, 
                quantity_required, last_transfusion_date, expected_next_transfusion_date, 
                status_of_bridge, frequency_in_days
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            bridge_id, True, patient_details.get('gender', 'Unknown'), 
            patient_details['blood_group'], 1.0, None, 
            (datetime.now() + timedelta(days=14)).strftime('%Y-%m-%d'), 
            True, 30
        ))
        
        # Link donors in user_bridges table
        for donor in selected_donors:
            cursor.execute("""
                INSERT INTO user_bridges (user_id, bridge_id, last_bridge_donation_date)
                VALUES (?, ?, ?)
            """, (donor['id'], bridge_id, None))
            
        conn.commit()
        conn.close()
        return bridge_id
    except Exception as e:
        print(f"Database update failed: {e}")
        return None

def agent_process_bridge_assignment(donors, patient_details):
    """
    Use Cohere LLM to select 8-10 bridge donors and provide the final report.
    """
    if not donors:
        return "No eligible donors found.", []

    top_candidates = donors[:15]
    
    donor_info = ""
    for i, d in enumerate(top_candidates):
        donor_info += f"{i+1}. Name: {d['name']}, Location: {d['area']}, {d['city']}, Reliability: {d['reliability']}, Last Donation: {d['last_donation']}\n"

    co = cohere.Client(COHERE_API_KEY)
    
    prompt = f"""
    You are a Bridge Donor Assignment Agent.
    
    Task: Assign 8 to 10 donors as permanent 'Bridge Donors' for a patient in need.
    
    Patient Details:
    - Blood Group: {patient_details['blood_group']}
    - Location: {patient_details['area']}, {patient_details['city']}
    
    Available Candidates:
    {donor_info}
    
    Requirement:
    1. Select the best 8 to 10 donors based on proximity and reliability.
    2. Rank them by priority.
    3. Explain the selection strategy for this specific bridge.
    
    Format as a professional 'Bridge Assignment Report'.
    """
    
    try:
        response = co.v2.chat(
            model=COHERE_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        
        text_content = []
        for item in response.message.content:
            if hasattr(item, 'text') and item.text:
                text_content.append(item.text)
        
        # For simplicity in this script, we take the top 10 from the ranked list to actually update the DB
        # The LLM output is for the user report.
        selected_for_db = donors[:10]
        
        return "\n".join(text_content), selected_for_db
    except Exception as e:
        return f"Error with Cohere: {e}", donors[:10]

def main():
    if len(sys.argv) < 4:
        print("Usage: python bridge_assignment_agent.py <blood_group> <city> <area> [gender]")
        return

    blood_group = sys.argv[1]
    city = sys.argv[2]
    area = sys.argv[3]
    gender = sys.argv[4] if len(sys.argv) > 4 else "Unknown"

    patient_details = {
        "blood_group": blood_group,
        "city": city,
        "area": area,
        "gender": gender
    }

    print(f"--- Bridge Donor Assignment Agent ---")
    print(f"Initializing Bridge for: {blood_group} patient in {area}, {city}")
    
    all_eligible = get_eligible_donors(blood_group)
    if not all_eligible:
        print("No eligible donors found.")
        return

    ranked_candidates = rank_donors_heuristically(all_eligible, city, area)
    
    print(f"Selecting and ranking Bridge Donors using AI...")
    report, selected_donors = agent_process_bridge_assignment(ranked_candidates, patient_details)
    
    print("\n--- Bridge Assignment Report ---\n")
    print(report)
    
    print("\nUpdating database with Bridge Assignment...")
    bridge_id = create_bridge_in_db(patient_details, selected_donors)
    
    if bridge_id:
        print(f"SUCCESS: New Bridge created with ID: {bridge_id}")
        print(f"Assigned {len(selected_donors)} donors to this bridge.")
    else:
        print("FAILURE: Could not update database.")

if __name__ == "__main__":
    main()
