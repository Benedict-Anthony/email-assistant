# ARCHITECTURE.md

**Project:** Email-Based Assistant
**Version:** 1.1
**Frontend:** Next.js
**Backend:** FastAPI
**Database:** Firestore (MongoDB API compatibility URL)

---

## 1. System Overview

The Email-Based Assistant is a **server-driven workflow system** that enables users to perform structured actions (e.g., updating data in Google Sheets or Airtable) via **email conversations only**.

Each user interaction flows through a **four-phase intelligence process** — _Clarify → Validate → Execute → Confirm_ — ensuring every automated action is explainable, traceable, and verifiable.

The system consists of four core layers:

1. **Frontend (Next.js Admin Panel)** — Internal dashboard for monitoring.
2. **Backend API (FastAPI)** — Core logic, communication, and action management.
3. **Database (MongoDB)** — Persistent data store for conversations, actions, and logs.
4. **Integration Layer** — External connectors (e.g., Gmail, Google Sheets, Airtable).

---

## 2. High-Level Architecture

```
                  ┌───────────────────────────┐
                  │        Email Users        │
                  │  (Send/Receive Emails)    │
                  └─────────────┬─────────────┘
                                │
                                ▼
                     ┌─────────────────────┐
                     │ Email Gateway Layer │
                     │ (IMAP/SMTP or Gmail │
                     │   API Integration)  │
                     └─────────┬───────────┘
                               │
                               ▼
                    ┌────────────────────────┐
                    │   FastAPI Backend API  │
                    │------------------------│
                    │ Conversation Engine    │
                    │ Action Orchestrator    │
                    │ LLM Intent Processor   │
                    │ Audit & Logging        │
                    └──────────┬─────────────┘
                               │
                               ▼
                    ┌────────────────────────┐
                    │       MongoDB          │
                    │ (Conversations, Logs,  │
                    │  Actions, Resources)   │
                    └──────────┬─────────────┘
                               │
                               ▼
                 ┌─────────────────────────────┐
                 │   Integration Connectors     │
                 │ (Google Sheets, Airtable,   │
                 │  Notion, etc.)              │
                 └──────────┬──────────────────┘
                               │
                               ▼
                ┌────────────────────────────────┐
                │  Next.js Admin Panel (Frontend) │
                │ - Conversation Viewer           │
                │ - Logs & Action Tracker         │
                │ - Integration Management        │
                │ - Status Dashboard              │
                └────────────────────────────────┘
```

---

## 3. Core Components

### 3.1 Frontend — Next.js (Admin Panel)

**Purpose:**
A secure internal dashboard for system administrators and developers to monitor the assistant’s activities and integrations.

**Responsibilities:**

- Display conversation logs and message histories
- Visualize workflow status (Clarify → Validate → Execute → Confirm)
- Manage integration credentials (e.g., Google OAuth, Airtable API keys)
- Monitor error logs and action performance
- Provide simple statistics (e.g., number of actions completed, failure rates)

**Stack:**

- Framework: **Next.js 15**
- UI: **TailwindCSS + ShadCN/UI**
- API Communication: **REST (Axios/Fetch)**
- Auth (optional): **NextAuth.js**
- Deployment: **Vercel, Render, or Docker**

---

### 3.2 Backend — FastAPI

**Purpose:**
Acts as the central intelligence and control unit for all business logic, email processing, and data handling.

**Responsibilities:**

- Parse inbound emails (IMAP/SMTP or Gmail API)
- Maintain conversation states and user contexts
- Trigger LLM-based intent clarification and validation
- Execute structured actions via the integration layer
- Send outbound confirmation emails
- Expose REST APIs for the admin panel
- Log all events in MongoDB for auditability

**Structure:**

```
backend/
 ├── app/
 │   ├── main.py                # Entry point
 │   ├── core/                  # Config, logging, and utilities
 │   ├── models/                # MongoDB models (Pydantic + Motor)
 │   ├── services/              # Business logic and integrations
 │   ├── routes/                # FastAPI endpoints
 │   ├── email/                 # Email processing logic
 │   ├── ai/                    # LLM-based processing
 │   └── schemas/               # Data models and contracts
```

---

### 3.3 Database — MongoDB

**Purpose:**
Stores persistent data such as messages, actions, logs, and integration metadata.

**Collections:**

- **conversations:** Each email thread → user context
- **messages:** Every inbound/outbound message
- **actions:** Requested structured operations
- **resources:** External data sources (e.g., linked Google Sheets)
- **logs:** Step-by-step record of workflow activity

**Design Notes:**

- Optimized for querying by thread ID and status
- Use of timestamps for audit trail reconstruction
- TTL indexes for optional log expiration

---

### 3.4 Integration Layer

**Purpose:**
Connects the assistant to external APIs and services for read/write operations.

**Supported Integrations (Phase 1):**

- Google Sheets
- Airtable

**Design:**
Each integration module follows a uniform interface:

```python
class IntegrationBase:
    async def fetch(self, resource_id: str): ...
    async def validate(self, action_payload: dict): ...
    async def execute(self, action_payload: dict): ...
```

---

### 3.5 Communication Layer

**Purpose:**
Handles inbound and outbound email communications.

**Responsibilities:**

- Connect to IMAP/SMTP or Gmail API
- Parse MIME emails into structured message objects
- Extract `thread_id`, `in_reply_to`, `cc`, and attachments
- Generate well-structured response emails
- Maintain thread continuity

---

### 3.6 LLM Processing Layer

**Purpose:**
Handles interpretation, clarification, and summarization of user instructions.

**Pipeline:**

1. **Intent Extraction:** Determine what the user wants.
2. **Clarification:** Ask questions if context is missing.
3. **Validation:** Simulate or check if the operation is feasible.
4. **Execution:** Apply the change through an integration.
5. **Confirmation:** Generate a result summary email.

**Implementation:**

- Can connect to **OpenAI API** or a **local LLM inference endpoint**.
- Strict token and safety management policies apply.

---

## 4. Data Flow Summary

1. **User sends an email** → Received via the email gateway.
2. **Email parsed** → Converted into structured `Message` object.
3. **Intent extraction** → LLM processes content and identifies task.
4. **Workflow initiated** → Backend triggers Clarify/Validate/Execute/Confirm phases.
5. **Integration call** → External API invoked to perform the requested operation.
6. **Confirmation email** → Sent back to the user summarizing outcome.
7. **Dashboard sync** → Admin panel fetches updated data via API.

---

## 5. API Communication

The Next.js frontend interacts with FastAPI via secure REST endpoints.

Example routes:

| Method | Endpoint                     | Description                    |
| ------ | ---------------------------- | ------------------------------ |
| `GET`  | `/api/v1/conversations`      | List conversations             |
| `GET`  | `/api/v1/conversations/{id}` | Fetch detailed thread data     |
| `GET`  | `/api/v1/actions/{id}`       | Get action and status          |
| `POST` | `/api/v1/resources/validate` | Validate resource connectivity |
| `GET`  | `/api/v1/admin/logs`         | Retrieve activity logs         |

---

## 6. Deployment Considerations

| Component        | Deployment Option              | Notes                                |
| ---------------- | ------------------------------ | ------------------------------------ |
| FastAPI Backend  | Render / DigitalOcean / Docker | Stateless, API-only                  |
| MongoDB          | Atlas / Self-hosted            | Cloud-managed preferred              |
| Next.js Frontend | Vercel / Render                | For internal use only                |
| Email Gateway    | Gmail API / Mailgun / AWS SES  | Requires secure credentials          |
| LLM Service      | OpenAI API / Local endpoint    | Key rotation and monitoring required |

---

## 7. Scalability & Security

- **Horizontal Scaling:** Backend stateless; scale via load balancer.
- **Data Integrity:** All actions validated before execution.
- **Encryption:** API keys stored encrypted using environment secrets (Google Secret Manager or env-injected in deploy).
- **Access Control:** Admin panel protected by internal auth.
- **Logging:** Detailed step-by-step traces for audits.
- **Error Handling:** Retry logic for transient failures.

---

## 8. Next Steps

- Implement backend scaffolding (`FastAPI` + `motor` + `pydantic`)
- Initialize frontend with Next.js + TailwindCSS + ShadCN
- Create `/api/conversations` and `/api/actions` endpoints
- Connect Firestore (MongoDB API URL) and verify schemas
- Build minimal email ingestion prototype
- Add LLM clarification logic (OpenAI or local model)

---

## 9. Key Architectural Principle

> **“Every action must be verifiable by reading its email thread and logs.”**
> Transparency, reliability, and auditability are the core of this system’s design.

---
