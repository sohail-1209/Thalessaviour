import os

files = ["admin_dashboard.py", "app.py", "bridge_assignment_agent.py", "emergency_donor_agent.py"]
secret = "bWHMWljxxVz5wxsM6tBivQSFWDqwtnhpP5YTLo1Q"

for f_path in files:
    if os.path.exists(f_path):
        with open(f_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        new_content = content.replace(secret, "")
        if new_content != content:
            with open(f_path, "w", encoding="utf-8", errors="ignore") as f:
                f.write(new_content)
            print(f"Purged secret from {f_path}")
