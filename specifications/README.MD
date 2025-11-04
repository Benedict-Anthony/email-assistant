# Email-Based Assistant — README (v1.0)

## Overview

The **Email-Based Assistant** is an automated system that communicates entirely through **email threads**, managing natural multi-user conversations, analyzing intents via LLMs, and safely performing data actions (e.g., modifying Google Sheets or Airtable).

It ensures **accuracy, transparency, and auditability** through a four-step action model — _Clarify → Validate → Execute → Confirm_ — with full persistence in MongoDB and a minimal admin dashboard for monitoring.

---

## Core Features

- 💬 **Email-native interface** — Users interact exclusively via email threads.
- 👥 **Multi-user awareness** — Handles CC’d participants with shared context.
- 🧠 **LLM reasoning engine** — Extracts intents and drives workflows.
- ⚙️ **Four-phase accuracy model** — Ensures safe, validated, and confirmable actions.
- 🗂️ **MongoDB persistence** — Stores all conversations, messages, and logs.
- 🧩 **Integrations** — Google Sheets and Airtable (inspect, validate, edit, confirm).
- 🔎 **Audit & visibility** — Internal admin panel for monitoring actions and messages.

---

## Tech Stack

| Layer             | Technology                      | Purpose                                                 |
| ----------------- | ------------------------------- | ------------------------------------------------------- |
| **Backend**       | FastAPI (Python 3.11+)          | REST API + orchestration engine                         |
| **Database**      | Firestore (MongoDB API URL)     | Persistent storage for conversations, actions, and logs |
| **Email Gateway** | SMTP provider (non-Google)      | Parse incoming/outgoing threaded emails                 |
| **LLM Engine**    | Vertex AI Gemini (Google)       | Intent parsing, reasoning, and clarifications           |
| **Integrations**  | Google Sheets API, Airtable API | Resource inspection and execution                       |
| **Admin Panel**   | Next.js or React (minimal)      | View logs, actions, and conversation states             |

---

## System Components

### 1. Email Gateway

Handles:

- Receiving and parsing inbound emails.
- Preserving email threading (`Message-ID`, `In-Reply-To`, `References`).
- Sending contextual replies with the correct recipients and thread continuity.

### 2. Conversation Manager

- Creates or retrieves conversation records based on email headers.
- Tracks participants, message history, and related actions.
- Ensures coherent context across multi-user threads.

### 3. Intent & Reasoning Engine

- Uses an LLM (e.g., GPT-4 or GPT-5) to interpret email content.
- Detects user intents and determines the correct workflow step.
- Extracts structured parameters for integrations (e.g., sheet names, cell ranges).

### 4. Action Orchestrator

Implements the **Four-Step Accuracy Workflow**:

1. **Clarify** – Confirm understanding with the user.
2. **Validate** – Inspect and verify the target resource.
3. **Execute** – Apply approved changes safely.
4. **Confirm** – Verify and summarize results for the user.

Each step is logged, resumable, and traceable.

### 5. Integration Layer

Adapters for supported systems:

- **Google Sheets:** read, validate, and update cells.
- **Airtable:** inspect base structure, verify fields, and modify records.
- Future-ready modular connectors (e.g., Notion, Trello, Docs).

### 6. Persistence Layer

Mongo-style collections (Motor/PyMongo against Firestore Mongo API):

- **Conversations:** participants, messages, and actions.
- **Messages:** sender, recipients, content, intents.
- **Actions:** workflow state, validation data, execution results, logs.
- **Resources:** metadata about connected external data sources.

### 7. Admin Dashboard

A small internal UI that enables:

- Viewing all active or archived conversations.
- Inspecting logs, messages, and action histories.
- Monitoring system activity and LLM responses.
- Managing integrations or credentials.

---

## Control Flow Summary

1. **Email Received →** Extract metadata and find or create conversation.
2. **LLM Intent Detection →** Determine next step or create action instance.
3. **Action Orchestrator →** Move through clarify/validate/execute/confirm stages.
4. **Integration Layer →** Interact with external APIs (Google Sheets, Airtable).
5. **MongoDB →** Persist updates, logs, and action results.
6. **Email Gateway →** Send concise status updates back to users.
7. **Admin Panel →** Displays real-time system visibility.

---

## Project Folder Structure (for Cursor AI)

```
email-assistant/
│
├── backend/
│   ├── main.py                  # FastAPI entrypoint
│   ├── core/
│   │   ├── config.py            # Settings & env variables
│   │   ├── database.py          # Firestore Mongo API connection (Motor/PyMongo)
│   │   ├── utils.py             # Shared helpers
│   │
│   ├── services/
│   │   ├── email_gateway.py     # Email receive/send handlers
│   │   ├── conversation.py      # Conversation manager logic
│   │   ├── orchestrator.py      # Four-step workflow controller
│   │   ├── integrations/
│   │   │   ├── google_sheets.py
│   │   │   ├── airtable.py
│   │   │   └── base_adapter.py
│   │   ├── llm_engine.py        # OpenAI/LLM reasoning
│   │
│   ├── models/
│   │   ├── conversation.py      # Schemas
│   │   ├── message.py
│   │   ├── action.py
│   │   ├── resource.py
│   │
│   ├── api/
│   │   ├── routes/
│   │   │   ├── conversations.py
│   │   │   ├── actions.py
│   │   │   └── logs.py
│   │   ├── __init__.py
│   │
│   ├── tests/
│   │   ├── test_email_flow.py
│   │   ├── test_actions.py
│   │   └── test_integrations.py
│   │
│   └── requirements.txt
│
├── frontend/ │ ├── (Next.js admin dashboard files) │
|   ├── admin-panel/
|   │   ├── pages/
|   │   │   ├── index.tsx
|   │   │   ├── conversations/
|   │   │   ├── actions/
|   │   │   └── logs/
|   │   ├── components/
|   │   └── package.json
|   │
|   ├── README.md
└── ARCHITECTURE.md (aligned)
```

---

## Environment Variables

| Variable                                  | Description                          |
| ----------------------------------------- | ------------------------------------ |
| `MONGODB_URL`                             | Firestore Mongo API URL              |
| `MONGODB_DB`                              | Database name (e.g., helpy-database) |
| `OPENAI_API_KEY`                          | API key for LLM reasoning            |
| `GOOGLE_CLOUD_PROJECT`                    | GCP project ID for Vertex AI         |
| `VERTEX_AI_LOCATION`                      | Vertex AI region (e.g., us-central1) |
| `GMAIL_CLIENT_ID` / `GMAIL_CLIENT_SECRET` | Gmail OAuth credentials              |
| `AIRTABLE_API_KEY`                        | Airtable API key                     |
| `SENDER_EMAIL`                            | Bot’s outbound email address         |
| `APP_ENV`                                 | `development` or `production`        |
| `WEBHOOK_SECRET`                          | Shared secret for HMAC               |

---

## Google Cloud Services to Enable

- Firestore (with MongoDB API compatibility URL)
- IAM & Service Accounts
- Service Usage API
- Cloud Resource Manager API
- Google Sheets API (for Sheets operations)
- Google Drive API (file access/sharing for service account)
- Secret Manager (optional, for storing credentials)
- Cloud Logging (optional)

Note: Gmail API is not required since email will use a non-Google provider.

## Local Development

1. Create `.env` in `backend/` with:

```
MONGODB_URL=mongodb://...firestore.goog:443/helpy-database?loadBalanced=true&tls=true&authMechanism=SCRAM-SHA-256&retryWrites=false
MONGODB_DB=helpy-database
WEBHOOK_SECRET=dev-secret
APP_ENV=development
```

2. Install deps and run API:

```
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

3. Test endpoints:

- GET `http://localhost:8000/api/v1/conversations`
- POST `http://localhost:8000/api/v1/messages/inbound` with sample JSON

---

## Design Priorities

1. **Accuracy and Verification First** — Never execute without validation.
2. **Transparency** — Every step logged, queryable, and visible.
3. **Modularity** — Loosely coupled services for easy maintenance.
4. **Auditability** — Persistent logs for every event.
5. **Collaboration** — Full support for multi-user threads.
6. **Safety** — Confirm results before reporting success.
7. **Clarity** — The bot communicates clearly and explains reasoning.

---

## Future Extensions

- Additional connectors (Notion, Trello, Docs)
- Slack/Chat API channel support
- Role-based permissions in admin dashboard
- In-app analytics for actions and usage

---

---
