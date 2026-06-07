import sqlite3
import cohere
import os
import json
import datetime
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("agent_progress.log"),
        logging.StreamHandler()
    ]
)

class MessagingAgent:
    def __init__(self, db_path=None, api_key=None, model=None):    
        self.db_path = db_path or os.getenv("DB_PATH", "blood_donation_oltp.db")
        self.api_key = api_key or os.getenv("COHERE_API_KEY")
        self.model = model or os.getenv("COHERE_MODEL", "command-a-03-2025")

        if self.api_key:
            try:
                self.co = cohere.Client(self.api_key)
            except Exception as e:
                logging.error(f"Failed to initialize Cohere client: {e}")
                self.co = None
        else:
            self.co = None

    def _get_db_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _log_event(self, event_type, recipient, details):
        log_entry = {
            "timestamp": datetime.datetime.now().isoformat(),      
            "event_type": event_type,
            "recipient": recipient,
            "details": details
        }
        with open("progress_logs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
        logging.info(f"Progress Logged: {event_type} to {recipient}")

    def generate_message(self, prompt, language="English"):        
        if self.co:
            try:
                full_prompt = f"{prompt}\n\nPlease write the message in {language}."
                if language != "English":
                    full_prompt += " If the language uses a non-Latin script, provide the script and a brief transliteration."        

                response = self.co.v2.chat(
                    model=self.model,
                    messages=[{"role": "user", "content": full_prompt}]
                )
                return response.message.content[0].text.strip()    
            except Exception as e:
                logging.error(f"Error generating message: {str(e)}")
                return f"[LLM Error: {str(e)[:50]}...]"

        return f"[Mock {language}] {prompt[:50]}..."

    def gratitude_memo(self, language="English"):
        conn = self._get_db_connection()
        cursor = conn.cursor()

        query = """
        SELECT DISTINCT u.first_name, u.last_name, u.phone_number, ds.donations_till_date, b.bridge_blood_group
        FROM users u
        JOIN user_donation_stats ds ON u.user_id = ds.user_id      
        JOIN user_bridges ub ON u.user_id = ub.user_id
        JOIN bridges b ON ub.bridge_id = b.bridge_id
        WHERE ub.last_bridge_donation_date IS NOT NULL
        LIMIT 3;
        """

        cursor.execute(query)
        donors = cursor.fetchall()
        results = []

        for donor in donors:
            first_name, last_name, phone, count, blood_group = donor
            name = f"{first_name} {last_name}"
            category = "First-time" if count == 1 else "Veteran"   

            prompt = f"Draft a personalized, warm gratitude message for a {category} blood donor named {name} who just fulfilled a 'bridge' donation requirement for {blood_group} blood. Keep it concise and heartfelt."

            message = self.generate_message(prompt, language=language)
            self._log_event("gratitude_memo", name, {"phone": phone, "message": message, "category": category, "language": language}) 
            results.append({"recipient": name, "phone": phone, "message": message})

        conn.close()
        return results

    def emergency_outreach(self, language="English"):
        conn = self._get_db_connection()
        cursor = conn.cursor()

        query = """
        SELECT u.first_name, u.last_name, u.phone_number, u.blood_group, u.city
        FROM users u
        LIMIT 3;
        """

        cursor.execute(query)
        donors = cursor.fetchall()
        results = []

        for donor in donors:
            first_name, last_name, phone, blood_group, city = donor
            name = f"{first_name} {last_name}"

            prompt = f"Write a warm, persuasive message to {name}, explaining that there is a critical shortage of {blood_group} blood in {city} and asking them to consider becoming a 'bridge donor'. Be urgent but compassionate."

            message = self.generate_message(prompt, language=language)
            self._log_event("emergency_outreach", name, {"phone": phone, "message": message, "type": "persuasion", "language": language})
            results.append({"recipient": name, "phone": phone, "message": message})

        conn.close()
        return results

    def get_logs(self, limit=20):
        logs = []
        if os.path.exists("progress_logs.jsonl"):
            with open("progress_logs.jsonl", "r", encoding="utf-8") as f:
                for line in f:
                    logs.append(json.loads(line))
        return logs[-limit:][::-1]
