import sqlite3
import cohere
from datetime import datetime, timedelta
import sys

# Cohere API Key provided by user
COHERE_API_KEY = ""
COHERE_MODEL = "command-a-plus-05-2026"

def get_eligible_donors(blood_group):
    """
    Fetch donors matching the blood group and who are eligible (last donation > 90 days ago).
    """
    try:
        conn = sqlite3.connect('blood_donation_oltp.db')
        cursor = conn.cursor()
        
        # Eligibility: typically 90 days between donations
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
        # Major weight for City match
        if donor['city'].lower() == target_city.lower():
            score += 1000
            # Even more weight for Area match
            if donor['area'].lower() == target_area.lower():
                score += 500
        donor['internal_score'] = score
        
    # Sort by score descending
    ranked = sorted(donors, key=lambda x: x['internal_score'], reverse=True)
    return ranked

def agent_assign_emergency_donors(donors, patient_details):
    """
    Use Cohere LLM to select and explain the top 8-10 emergency donors.
    """
    if not donors:
        return "No eligible donors found for the specified criteria."

    # Send top 15 candidates to LLM for final selection of 8-10
    top_candidates = donors[:15]
    
    donor_info = ""
    for i, d in enumerate(top_candidates):
        donor_info += f"{i+1}. Name: {d['name']}, Location: {d['area']}, {d['city']}, Reliability: {d['reliability']}, Last Donation: {d['last_donation']}\n"

    co = cohere.Client(COHERE_API_KEY)
    
    prompt = f"""
    You are an Emergency Blood Allocation Agent.
    
    A patient requires urgent blood donation and currently has no assigned donor bridge.
    
    Patient Details:
    - Blood Group: {patient_details['blood_group']}
    - Location: {patient_details['area']}, {patient_details['city']}
    
    Potential Donors (Pre-ranked by proximity and reliability):
    {donor_info}
    
    Task:
    Select the best 8 to 10 donors from the list above to be assigned as emergency donors for this patient.
    Rank them in order of priority.
    Briefly explain why this group was chosen, focusing on the balance between high reliability and physical proximity.
    
    Format the output as a formal Emergency Donor Assignment List for medical staff.
    """
    
    try:
        response = co.v2.chat(
            model=COHERE_MODEL,
            messages=[{"role": "user", "content": prompt}]
        )
        # Extract text from the response content items
        text_content = []
        for item in response.message.content:
            if hasattr(item, 'text') and item.text:
                text_content.append(item.text)
        return "\n".join(text_content) if text_content else "No response received from agent."
    except Exception as e:
        # Fallback to simple list if LLM fails
        fallback_msg = f"Error communicating with Cohere: {e}\n\nTop 10 Emergency Donor Assignments (Heuristic Rank):\n"
        for i, d in enumerate(donors[:10]):
            fallback_msg += f"{i+1}. {d['name']} ({d['area']}, {d['city']}) - Reliability: {d['reliability']}\n"
        return fallback_msg

def main():
    if len(sys.argv) < 4:
        print("Usage: python emergency_donor_agent.py <blood_group> <city> <area>")
        print("Example: python emergency_donor_agent.py \"O Positive\" \"Hyderabad\" \"Jubilee Hills\"")
        return

    blood_group = sys.argv[1]
    city = sys.argv[2]
    area = sys.argv[3]

    patient_details = {
        "blood_group": blood_group,
        "city": city,
        "area": area
    }

    print(f"--- Emergency Donor Assignment Agent ---")
    print(f"Patient requires: {blood_group} in {area}, {city}")
    print("Fetching and ranking eligible donors...")
    
    all_eligible = get_eligible_donors(blood_group)
    
    if not all_eligible:
        print(f"Critical: No eligible {blood_group} donors found in database.")
        return

    ranked_candidates = rank_donors_heuristically(all_eligible, city, area)
    
    print(f"Analyzing {len(ranked_candidates)} candidates for emergency assignment...")
    assignment_list = agent_assign_emergency_donors(ranked_candidates, patient_details)
    
    print("\n--- Emergency Donor Assignment List ---\n")
    print(assignment_list)

if __name__ == "__main__":
    main()
