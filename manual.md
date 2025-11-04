# Email Assistant — Manual

## 1) What this app does

- Receives messages (simulating inbound email) and groups them by conversation (thread).
- Lets you view messages in a conversation and post a context-aware reply for testing.
- Provides admin endpoints to dry-run SendGrid email and AWS SNS SMS sending without real credentials.

## 2) Prerequisites

- Python 3.9+
- A virtual environment (recommended)
- Firestore MongoDB API URL
- Example env file: see `env-example.md`

## 3) Setup

1. Create and activate a venv:

```
cd backend
python -m venv env
env\Scripts\activate
```

2. Install dependencies:

```
pip install -r requirements.txt
```

3. Create a local `.env` (or export env vars) using `env-example.md` as reference. Required for dev:

- `MONGODB_URL` — Firestore Mongo API URL
- `MONGODB_DB` — Database name (e.g., helpy-database)
- Optional: `GOOGLE_APPLICATION_CREDENTIALS` path if you will later use Google SDKs
- Optional: `EMAIL_PROVIDER`, `SMS_PROVIDER`, `SENDGRID_API_KEY`, `AWS_*` for transport tests

Note: The app does not auto-load a `.env`. Set OS environment variables in the shell you use to launch uvicorn, or use a dotenv runner.

### Environment setup examples (pick your shell)

- PowerShell:

```
$env:GOOGLE_APPLICATION_CREDENTIALS="C:\\Users\\you\\path\\to\\key.json"
$env:GOOGLE_CLOUD_PROJECT="your-project-id"
$env:VERTEX_AI_LOCATION="us-central1"
$env:MONGODB_URL="mongodb://user:pass@...firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false"
$env:MONGODB_DB="helpy-database"
```

- Command Prompt:

```
set "GOOGLE_APPLICATION_CREDENTIALS=C:\\Users\\you\\path\\to\\key.json"
set "GOOGLE_CLOUD_PROJECT=your-project-id"
set "VERTEX_AI_LOCATION=us-central1"
set "MONGODB_URL=mongodb://user:pass@...firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false"
set "MONGODB_DB=helpy-database"
```

- Git Bash:

```
export GOOGLE_APPLICATION_CREDENTIALS="/c/Users/you/path/to/key.json"
export GOOGLE_CLOUD_PROJECT="your-project-id"
export VERTEX_AI_LOCATION="us-central1"
export MONGODB_URL="mongodb://user:pass@...firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false"
export MONGODB_DB="helpy-database"
```

## 4) Run the API

```
uvicorn app.main:app --reload --port 8000
```

Server: `http://localhost:8000`

## 5) Core API (Base: /api/v1)

- Conversations
  - `GET /api/v1/conversations` — list
  - `GET /api/v1/conversations/{id}` — detail
  - `GET /api/v1/conversations/{id}/messages` — list messages in a thread
- Messages (simulate inbound email)
  - `POST /api/v1/messages/inbound`
    - Example body:
    ```json
    {
      "message_id": "m1",
      "thread_id": "thread_abc",
      "sender": "user@example.com",
      "to": ["bot@assistant.com"],
      "subject": "Set A1=100",
      "body_text": "Please update A1 to 100",
      "attachments": []
    }
    ```
- Context reply (testing)

  - `POST /api/v1/conversations/{id}/reply`
    - Example body:
    ```json
    { "body_text": "Acknowledged, working on it." }
    ```

- Chat (Google Sheets + LLM)
  - `POST /api/v1/chat/start` — Start a new chat conversation
    - Returns: `{ "conversation_id": "chat_7b813d3346d5" }`
  - `POST /api/v1/chat/{conversation_id}` — Send message with optional Google Sheets URL
    - Content-Type: `application/json`
    - Body:
    ```json
    {
      "message": "What columns are in this sheet?",
      "google_sheets_url": "https://docs.google.com/spreadsheets/d/1abc123/edit"
    }
    ```
    - **How to use in Swagger UI:**
      1. Click "Try it out" on the `/api/v1/chat/{conversation_id}` endpoint
      2. Enter your `conversation_id` (from `/chat/start`)
      3. In the Request body, enter your JSON:
         ```json
         {
           "message": "Hello, how can you help me to edit an excel sheet?",
           "google_sheets_url": null
         }
         ```
      4. Or with a Google Sheets URL:
         ```json
         {
           "message": "What columns are in this sheet?",
           "google_sheets_url": "https://docs.google.com/spreadsheets/d/1abc123/edit"
         }
         ```
      5. Click "Execute"
    - **cURL example:**
    ```bash
    curl -X POST "http://localhost:8000/api/v1/chat/chat_7b813d3346d5" \
      -H "Content-Type: application/json" \
      -d '{
        "message": "What columns are in this sheet?",
        "google_sheets_url": "https://docs.google.com/spreadsheets/d/1abc123/edit"
      }'
    ```
  - `GET /api/v1/chat/list` — List all chat conversations
  - `GET /api/v1/chat/{conversation_id}/history` — Get full chat history
- AI (Vertex AI Gemini)
  - `POST /api/v1/ai/intent`
    - Body: `{ "conversation_id": "thread_abc" }`
  - `POST /api/v1/ai/summarize`
    - Body: `{ "conversation_id": "thread_abc" }`

## 6) Admin test endpoints (dry-run)

- Email dry-run
  - `POST /api/v1/admin/test-email`
  - Body:
  ```json
  {
    "to": "you@example.com",
    "subject": "Test",
    "body_text": "Hello",
    "dry_run": true
  }
  ```
- SMS dry-run
  - `POST /api/v1/admin/test-sms`
  - Body:
  ```json
  {
    "to": "+15551234567",
    "body_text": "Hello",
    "dry_run": true
  }
  ```
- Health/summary
  - `GET /api/v1/admin/heartbeat`
  - `GET /api/v1/admin/summary`

Note: These admin endpoints are for development/testing. When real provider credentials are ready, the same transport layer can be switched from dry-run to actual sends via environment variables.

## 7) Data model (Firestore Mongo API)

Collections used:

- `conversations` — metadata & participants
- `messages` — inbound/outbound items with timestamps
- `actions` — workflow items (validate/execute/confirm)
- `logs` — audit trail

## 8) Typical testing flow

**Chat with Google Sheets:**

1. Start a new chat:
   - POST `/api/v1/chat/start` to get a `conversation_id`
2. Send a message with optional Google Sheets URL:
   - POST `/api/v1/chat/{conversation_id}` with JSON:
     ```json
     {
       "message": "What columns are in this sheet?",
       "google_sheets_url": "https://docs.google.com/spreadsheets/d/1abc123/edit"
     }
     ```
   - Or without Google Sheets URL:
     ```json
     {
       "message": "Hello, how can you help me?",
       "google_sheets_url": null
     }
     ```
3. Continue the conversation:
   - POST `/api/v1/chat/{conversation_id}` again with follow-up questions
4. View chat history:
   - GET `/api/v1/chat/{conversation_id}/history` to see all messages
5. List all chats:
   - GET `/api/v1/chat/list` to see all conversations

**Email simulation:**

1. Create thread messages:
   - POST `/api/v1/messages/inbound` with the same `thread_id` multiple times.
2. Read the thread:
   - GET `/api/v1/conversations/{thread_id}/messages`
3. Reply with context:
   - POST `/api/v1/conversations/{thread_id}/reply`
4. Try transport dry-runs:
   - POST `/api/v1/admin/test-email` and `/api/v1/admin/test-sms`
5. Use AI endpoints:
   - POST `/api/v1/ai/intent` and `/api/v1/ai/summarize`

## 9) Configuration reference

See `specifications/README.MD` and `env-example.md` for complete environment variables. Key variables:

- `MONGODB_URL` (required)
- `MONGODB_DB` (required)
- `EMAIL_PROVIDER` (sendgrid|ses|mock)
- `SMS_PROVIDER` (sns|mock)
- `SENDGRID_API_KEY`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (when moving beyond dry-run)
- `GOOGLE_APPLICATION_CREDENTIALS` (for future Google SDK usage)

## 10) Troubleshooting

- Pydantic error about `BaseSettings`:
  - Ensure `pydantic-settings` is installed and imported in `app/core/config.py`.
- PyMongo/Motor import error (`_QUERY_OPTIONS`):
  - Use the pinned versions in `backend/requirements.txt`.
- Python 3.9 typing error (`type | None`):
  - The code uses `Optional[...]` to support 3.9.
- Connection issues:
  - Verify `MONGODB_URL` points to the Firestore Mongo API URL and the DB is reachable over TLS.

## 12) Removing local env and unsetting variables (cleanup)

- Delete any local env files (if created):
  - PowerShell/CMD: `del .env .env.local 2> NUL`
  - Git Bash: `rm -f .env .env.local`
- Unset variables in current session:
  - PowerShell: `Remove-Item Env:\GOOGLE_APPLICATION_CREDENTIALS` (repeat for others)
  - CMD: `set GOOGLE_APPLICATION_CREDENTIALS=` (repeat for others)
  - Git Bash: `unset GOOGLE_APPLICATION_CREDENTIALS` (repeat for others)

## 11) Production notes

- Use a secret manager (or runtime identity on GCP) instead of storing JSON keys in the image.
- Set providers & credentials via environment variables.
- Lock down admin endpoints behind authentication for non-dev environments.
