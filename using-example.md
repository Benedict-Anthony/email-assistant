# Using Example — Email Assistant

This walkthrough shows how to run the API locally and simulate a full flow: create a thread, list messages, reply with context, and use Gemini (Vertex AI) for intent and summary. It includes copy‑paste commands for CMD, PowerShell, and Git Bash.

## 0) Prereqs

- Python 3.9+ (3.10+ recommended)
- Firestore Mongo API URI (MONGODB_URL)
- Google service account JSON and project info
  - GOOGLE_APPLICATIONS_CREDENTIALS → path to JSON
  - GOOGLE_CLOUD_PROJECT → e.g., helpy-proto-1
  - VERTEX_AI_LOCATION → e.g., us-central1

## 1) Install and run

```
cd backend
pip install -r requirements.txt
```

Start the server (run from the same shell where you set env vars below):

```
uvicorn app.main:app --reload --port 8000
```

Server URL: http://localhost:8000

## 2) Set environment variables (pick one shell)

### Command Prompt (CMD)

```
set "GOOGLE_APPLICATION_CREDENTIALS=C:\Users\you\path\to\key.json"
set "GOOGLE_CLOUD_PROJECT=your-project-id"
set "VERTEX_AI_LOCATION=us-central1"
set "MONGODB_URL=mongodb://user:pass@<project>.nam5.firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false"
set "MONGODB_DB=helpy-database"
```

### PowerShell

```
$env:GOOGLE_APPLICATION_CREDENTIALS="C:\Users\you\path\to\key.json"
$env:GOOGLE_CLOUD_PROJECT="your-project-id"
$env:VERTEX_AI_LOCATION="us-central1"
$env:MONGODB_URL="mongodb://user:pass@<project>.nam5.firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false"
$env:MONGODB_DB="helpy-database"
```

### Git Bash

```
export GOOGLE_APPLICATION_CREDENTIALS="/c/Users/you/path/to/key.json"
export GOOGLE_CLOUD_PROJECT="your-project-id"
export VERTEX_AI_LOCATION="us-central1"
export MONGODB_URL="mongodb://user:pass@<project>.nam5.firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false"
export MONGODB_DB="helpy-database"
```

Note: Run uvicorn from the same shell after setting these.

## 3) Simulate a conversation (thread)

Create messages in a thread `thread_abc`:

```
curl -s http://localhost:8000/api/v1/messages/inbound \
 -H "Content-Type: application/json" \
 -d '{
  "message_id":"m1",
  "thread_id":"thread_abc",
  "sender":"user@example.com",
  "to":["bot@assistant.com"],
  "subject":"Set A1=100",
  "body_text":"Please update A1 to 100",
  "attachments":[]
 }'
```

Add another message (same thread):

```
curl -s http://localhost:8000/api/v1/messages/inbound \
 -H "Content-Type: application/json" \
 -d '{
  "message_id":"m2",
  "thread_id":"thread_abc",
  "sender":"user@example.com",
  "to":["bot@assistant.com"],
  "subject":"Re: Set A1=100",
  "body_text":"Confirming again: set A1 to 100.",
  "attachments":[]
 }'
```

List messages:

```
curl -s http://localhost:8000/api/v1/conversations/thread_abc/messages
```

## 4) Context-aware reply

Let the system create a simple context summary and store a bot reply:

```
curl -s -X POST http://localhost:8000/api/v1/conversations/thread_abc/reply \
 -H "Content-Type: application/json" -d '{}'
```

## 5) AI (Gemini via Vertex AI)

Intent extraction:

```
curl -s -X POST http://localhost:8000/api/v1/ai/intent \
 -H "Content-Type: application/json" \
 -d '{"conversation_id":"thread_abc"}'
```

Thread summary:

```
curl -s -X POST http://localhost:8000/api/v1/ai/summarize \
 -H "Content-Type: application/json" \
 -d '{"conversation_id":"thread_abc"}'
```

If you see an auth error, re-check:

- GOOGLE_APPLICATION_CREDENTIALS points to a valid JSON and is readable
- GOOGLE_CLOUD_PROJECT is set (e.g., helpy-proto-1)
- Vertex AI API is enabled in that project and region

## 6) Transport dry-runs (optional)

Email dry-run (SendGrid payload formatting):

```
curl -s -X POST http://localhost:8000/api/v1/admin/test-email \
 -H "Content-Type: application/json" \
 -d '{
  "to":"you@example.com",
  "subject":"Test",
  "body_text":"Hello",
  "dry_run":true
 }'
```

SMS dry-run (AWS SNS payload formatting):

```
curl -s -X POST http://localhost:8000/api/v1/admin/test-sms \
 -H "Content-Type: application/json" \
 -d '{
  "to":"+15551234567",
  "body_text":"Hello",
  "dry_run":true
 }'
```

## 7) Cleanup

Unset variables in your current shell when done:

- PowerShell: `Remove-Item Env:\GOOGLE_APPLICATION_CREDENTIALS` (repeat for others)
- CMD: `set GOOGLE_APPLICATION_CREDENTIALS=` (repeat for others)
- Git Bash: `unset GOOGLE_APPLICATION_CREDENTIALS` (repeat for others)

Optionally delete `.env` files (if created):

- CMD/PowerShell: `del .env .env.local 2> NUL`
- Git Bash: `rm -f .env .env.local`


















