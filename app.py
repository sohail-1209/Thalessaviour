from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
import sqlite3
import pandas as pd
import cohere
import uuid
import json
from datetime import datetime, timedelta
import uvicorn
import os
from dotenv import load_dotenv

from messaging_agent_logic import MessagingAgent

# Load environment variables
load_dotenv()

app = FastAPI()
messaging_agent = MessagingAgent()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
COHERE_API_KEY = os.getenv("COHERE_API_KEY", "")
COHERE_MODEL = os.getenv("COHERE_MODEL", "command-a-03-2025")
DB_PATH = os.getenv("DB_PATH", 'blood_donation_oltp.db')

def get_db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.get("/")
async def root():
    return RedirectResponse(url="/thalessaviour_hub.html")

@app.get("/api/stats")
async def get_stats():
    conn = get_db_conn()
    stats = {}
    try:
        stats['total_donors'] = conn.execute("SELECT COUNT(*) FROM users WHERE role LIKE '%Donor%'").fetchone()[0]
        stats['active_bridges'] = conn.execute("SELECT COUNT(*) FROM bridges WHERE bridge_status = 1").fetchone()[0]
        donations = conn.execute("SELECT SUM(donations_till_date) FROM user_donation_stats").fetchone()[0]
        stats['total_donations'] = int(donations) if donations else 0
        
        # Data for charts
        bg_data = conn.execute("SELECT blood_group, COUNT(*) as count FROM users WHERE status = 'active' GROUP BY blood_group").fetchall()
        stats['blood_groups'] = {row['blood_group']: row['count'] for row in bg_data if row['blood_group']}
        
        city_data = conn.execute("SELECT city, COUNT(*) as count FROM users WHERE status = 'active' GROUP BY city ORDER BY count DESC LIMIT 5").fetchall()
        stats['cities'] = {row['city']: row['count'] for row in city_data if row['city']}
        
    finally:
        conn.close()
    return stats

@app.get("/api/donors")
async def get_donors(blood_group: str = None, search: str = None):
    conn = get_db_conn()
    query = """
        SELECT u.first_name, u.last_name, u.blood_group, u.city, u.area, u.reliability_score, s.last_donation_date 
        FROM users u 
        JOIN user_donation_stats s ON u.user_id = s.user_id 
        WHERE u.status = 'active'
    """
    params = []
    if blood_group and blood_group != "All Blood Groups":
        query += " AND u.blood_group = ?"
        params.append(blood_group)
    if search:
        query += " AND (u.first_name LIKE ? OR u.last_name LIKE ? OR u.city LIKE ? OR u.area LIKE ?)"
        search_val = f"%{search}%"
        params.extend([search_val, search_val, search_val, search_val])
    
    query += " LIMIT 100"
    
    try:
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()

@app.post("/api/assign")
async def assign_bridge(request: Request):
    data = await request.json()
    p_bg = data.get('blood_group')
    p_city = data.get('city')
    p_area = data.get('area')
    
    conn = get_db_conn()
    three_months_ago = (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')
    
    # Fetch and Rank
    query = """
    SELECT u.user_id, u.first_name, u.last_name, u.blood_group, u.city, u.area, u.reliability_score, s.last_donation_date
    FROM users u JOIN user_donation_stats s ON u.user_id = s.user_id
    WHERE u.blood_group = ? AND (s.last_donation_date IS NULL OR s.last_donation_date <= ?) AND u.status = 'active'
    """
    df = pd.read_sql_query(query, conn, params=(p_bg, three_months_ago))
    
    if df.empty:
        conn.close()
        return {"error": "No eligible donors found."}
    
    def score_donor(row):
        score = row['reliability_score']
        if row['city'].lower() == p_city.lower():
            score += 1000
            if row['area'].lower() == p_area.lower():
                score += 500
        return score
    
    df['score'] = df.apply(score_donor, axis=1)
    top_10 = df.sort_values(by='score', ascending=False).head(10)
    
    # LLM Report
    donor_info = ""
    for i, (_, d) in enumerate(top_10.iterrows()):
        donor_info += f"{i+1}. {d['first_name']} {d['last_name']}, {d['area']}, {d['city']}, Rel: {d['reliability_score']}\n"
    
    co = cohere.Client(COHERE_API_KEY)
    prompt = f"Assign these 10 donors as a permanent 'Bridge' for a {p_bg} patient in {p_area}, {p_city}. Rank them and explain why this selection is optimal. Use markdown. Donors:\n{donor_info}"
    
    try:
        response = co.v2.chat(model=COHERE_MODEL, messages=[{"role": "user", "content": prompt}])
        report = "".join([item.text for item in response.message.content if hasattr(item, 'text')])
        
        # Save to DB
        bridge_id = uuid.uuid4().hex
        conn.execute("INSERT INTO bridges (bridge_id, bridge_status, bridge_blood_group, quantity_required, status_of_bridge) VALUES (?, ?, ?, ?, ?)", 
                     (bridge_id, 1, p_bg, 1.0, 1))
        for _, row in top_10.iterrows():
            conn.execute("INSERT INTO user_bridges (user_id, bridge_id) VALUES (?, ?)", (row['user_id'], bridge_id))
        conn.commit()
        
        return {"report": report, "bridge_id": bridge_id, "donors": top_10.to_dict('records')}
    except Exception as e:
        return {"error": str(e)}
    finally:
        conn.close()

# Volunteer Registration Endpoint
@app.post("/api/forms/volunteer-registration")
async def register_volunteer(request: Request):
    payload = await request.json()
    created_at = datetime.utcnow().isoformat() + "Z"
    
    def as_bool(v):
        return 1 if bool(v) else 0

    conn = get_db_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO volunteer_registrations (
              full_name,
              contact_number,
              primary_languages_spoken,
              availability_windows,
              prior_experience,
              data_handling_agreement,
              created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.get("fullName", "").strip(),
                payload.get("contactNumber", "").strip(),
                json.dumps(payload.get("primaryLanguagesSpoken", []), ensure_ascii=False),
                json.dumps(payload.get("availabilityWindows", []), ensure_ascii=False),
                as_bool(payload.get("priorExperience")),
                as_bool(payload.get("dataHandlingAgreement")),
                created_at,
            ),
        )
        conn.commit()
        new_id = cur.lastrowid
        return {"ok": True, "id": new_id, "createdAt": created_at}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    finally:
        conn.close()

# Messaging Agent Endpoints
@app.post("/api/messaging/gratitude")
async def trigger_gratitude(request: Request):
    data = await request.json()
    lang = data.get("language", "English")
    results = messaging_agent.gratitude_memo(language=lang)
    return {"ok": True, "results": results}

@app.post("/api/messaging/outreach")
async def trigger_outreach(request: Request):
    data = await request.json()
    lang = data.get("language", "English")
    results = messaging_agent.emergency_outreach(language=lang)
    return {"ok": True, "results": results}

@app.get("/api/messaging/logs")
async def get_messaging_logs():
    return messaging_agent.get_logs()

# Mount the static files (HTML, CSS, JS) from the new frontend
app.mount("/", StaticFiles(directory="frontend/src", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
