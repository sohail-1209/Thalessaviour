# Implementation Plan: Personalised Messaging Agent Integration

## Objective
Integrate the "Personalised Messaging Agent" POC into the unified Thalessaviour platform, providing administrators with a UI to trigger AI-generated gratitude memos and emergency outreach.

## Key Files
- **New Logic:** `messaging_agent_logic.py` (migrated from POC)
- **Backend:** `app.py` (new API endpoints)
- **Frontend:** `frontend/src/admin_portal_command_center.html` (new UI section)

## Steps

### Phase 1: Logic Migration
1.  Create `messaging_agent_logic.py` in the workspace root.
2.  Adapt the `MessagingAgent` class to be used as a library (remove CLI `main()` and `input()` calls).
3.  Ensure it uses the existing `blood_donation_oltp.db`.
4.  Update logging to write to `frontend/src/messaging_logs.jsonl` so the frontend can read it (or keep it in root and serve via API). Let's serve via API for security.

### Phase 2: Backend API Expansion
1.  In `app.py`, import `MessagingAgent` from `messaging_agent_logic.py`.
2.  Add endpoints:
    *   `POST /api/messaging/gratitude`: Triggers `gratitude_memo`. Accepts `language` in JSON.
    *   `POST /api/messaging/outreach`: Triggers `emergency_outreach`. Accepts `language` in JSON.
    *   `GET /api/messaging/logs`: Returns entries from `progress_logs.jsonl`.

### Phase 3: Frontend UI Integration
1.  Update `frontend/src/admin_portal_command_center.html`:
    *   Add "Messaging Agent" to the sidebar.
    *   Create `<div id="section-messaging" class="hidden space-y-8">`.
    *   Add two cards: "Gratitude Memo Campaign" and "Emergency Outreach Campaign".
    *   Each card features:
        *   Language dropdown (English, Hindi, Telugu, etc.).
        *   "Trigger Campaign" button.
        *   Results area to show generated messages.
    *   Add a "Recent Activity" table at the bottom to show logs.
2.  Update JavaScript `showSection` to handle 'messaging'.
3.  Implement `triggerMessaging(type)` and `loadMessagingLogs()` functions.

## Verification
1.  **Run Server**: `python app.py`.
2.  **Test UI**: Navigate to Admin Portal -> Messaging Agent.
3.  **Trigger Gratitude**: Select "Telugu", click trigger, verify AI generates messages and they appear in the UI and logs.
4.  **Trigger Outreach**: Select "Hindi", click trigger, verify persuasive messages are generated.
5.  **Check Logs**: Verify the activity feed updates in real-time.