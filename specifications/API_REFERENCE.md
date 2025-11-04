# Email-Based Assistant

---

## 1. Overview

This document provides the API design for the **Email-Based Assistant** backend, implemented with **FastAPI**. These endpoints expose conversation management, action orchestration, and resource integration functionalities for both the email workflow and the admin panel (Next.js frontend).

---

---

## 1. Authentication

- **Auth Method:** Bearer Token (JWT) or API Key.
- **Headers:**

  ```http
  Authorization: Bearer <token>
  Content-Type: application/json
  ```

---

## 4. Endpoints (Base Path: `/api/v1`)

### 4.1 Conversations

#### `GET /api/v1/conversations`

Returns a list of all conversations.

```json
Response 200 OK
[
  {
    "_id": "thread_123",
    "participants": ["user@example.com", "bot@assistant.com"],
    "status": "active",
    "updated_at": "2025-10-25T10:00:00Z"
  }
]
```

**Query Params:**

- `status` (optional): filter by status (`active`, `archived`).

---

#### `GET /api/v1/conversations/{id}`

Retrieve full details of a conversation.

```json
Response 200 OK
{
  "_id": "thread_123",
  "participants": [...],
  "messages": [...],
  "current_actions": [...]
}
```

---

#### `POST /api/v1/conversations`

Create a new conversation manually (admin use).

```json
Request Body
{
  "participants": ["user@example.com"],
  "subject": "New thread subject"
}
```

---

### 4.2 Messages

#### `POST /api/v1/messages/inbound`

Endpoint for receiving inbound emails (webhook).

```json
Request Body
{
  "message_id": "msg_123",
  "thread_id": "thread_123",
  "from": "user@example.com",
  "to": ["bot@assistant.com"],
  "subject": "Help with Sheet",
  "body_text": "Please update cell A1 to 100",
  "attachments": []
}
```

**Behavior:**

- Detects or creates a conversation.
- Triggers intent detection workflow.

---

#### `GET /api/v1/conversations/{conversation_id}/messages`

Returns all messages for a conversation.

```json
Response 200 OK
[
  {
    "_id": "msg_1",
    "sender": "user@example.com",
    "subject": "Help with Sheet",
    "timestamp": "2025-10-25T10:00:00Z"
  }
]
```

---

### 4.3 Actions

#### `GET /api/v1/actions`

List all actions or filter by conversation.
**Query Params:**

- `conversation_id`: Filter actions for a specific thread.

```json
Response 200 OK
[
  {
    "_id": "act_1",
    "conversation_id": "thread_123",
    "step": "validate",
    "resource_type": "google_sheets"
  }
]
```

---

#### `POST /api/v1/actions`

Manually create or trigger an action.

```json
Request Body
{
  "conversation_id": "thread_123",
  "resource_type": "google_sheets",
  "operation": "update_cell",
  "params": {"sheet_id": "abc123", "cell": "A1", "value": 100}
}
```

**Response:**
Returns created action and initial validation result.

---

#### `PATCH /api/v1/actions/{id}`

Update an existing action step or mark confirmation.

```json
Request Body
{
  "step": "confirm",
  "confirmed": true
}
```

---

### 4.4 Resources

#### `GET /api/v1/resources`

Retrieve a list of connected resources.

```json
Response 200 OK
[
  {
    "_id": "res_1",
    "type": "google_sheets",
    "owner_email": "user@example.com",
    "metadata": {"title": "Sales Data"}
  }
]
```

#### `POST /api/v1/resources/validate`

Validate resource connection and schema.

```json
Request Body
{
  "resource_id": "res_1"
}
```

**Response:**

```json
{
  "valid": true,
  "fields": ["A", "B", "C"],
  "last_validated_at": "2025-10-26T09:00:00Z"
}
```

---

### 4.5 Admin Panel API

Used by the Next.js frontend for monitoring.

#### `GET /api/v1/admin/summary`

Returns overall system statistics.

```json
Response 200 OK
{
  "total_conversations": 234,
  "active_actions": 45,
  "pending_validations": 12,
  "last_email_received": "2025-10-26T08:55:00Z"
}
```

#### `GET /api/v1/admin/logs`

Returns paginated system logs.

```json
Response 200 OK
{
  "page": 1,
  "logs": [
    {
      "event_type": "execute_complete",
      "message": "Updated Sheet A1 successfully",
      "timestamp": "2025-10-26T09:30:00Z"
    }
  ]
}
```

---

### 4.6 AI (Vertex AI Gemini)

#### `POST /api/v1/ai/intent`

Request:

```json
{ "conversation_id": "thread_123" }
```

Response 200 OK:

```json
{ "intent": "User asks to update Google Sheet cell A1 to 100." }
```

#### `POST /api/v1/ai/summarize`

Request:

```json
{ "conversation_id": "thread_123" }
```

Response 200 OK:

```json
{
  "summary": "- User requested A1=100\n- Bot acknowledged\n- Awaiting confirmation"
}
```

## 5. Error Handling

All endpoints follow this structure for errors:

```json
{
  "error": true,
  "message": "Validation failed: Sheet not found",
  "code": 404
}
```

---

## 6. Webhooks and Automation

- **Inbound Email Webhook**: `POST /api/v1/messages/inbound`
- **Action Completion Webhook**: `POST /api/v1/webhooks/actions/{id}/complete`
- **Scheduled Health Check**: `GET /api/v1/admin/heartbeat`

### 6.1 Webhook Security

- Signature: `X-Signature: sha256=<hmac>` using shared secret
- Timestamp header: `X-Timestamp`
- Verify within 5 minutes and enforce replay protection

### 6.2 Action Completion Payload

```json
{
  "action_id": "act_1",
  "status": "success",
  "result": { "rows_updated": 1 },
  "completed_at": "2025-10-26T09:30:00Z"
}
```

---

## 7. Rate Limiting

- 100 requests/minute per token.
- Burst handling via Redis cache.

---

## 8. Versioning

- Current version: `v1`
- Future updates will maintain backward compatibility until major release.

---

## 9. Notes

- Next.js admin dashboard consumes endpoints under `/admin/*`.
- All POST and PATCH endpoints require authentication.
- Designed for modular integration of additional connectors beyond Google Sheets and Airtable.
