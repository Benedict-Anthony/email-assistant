# Email-Based Assistant

---

## 1. Overview

This document defines the database schema for the **Email-Based Assistant**, implemented using **MongoDB (via Firestore interface)**. The schema is designed to maintain full conversation history, user actions, and resource states with traceability and persistence.

---

## 2. Collections Summary

| Collection      | Purpose                                                                       |
| --------------- | ----------------------------------------------------------------------------- |
| `conversations` | Stores conversation metadata, participants, and message threads.              |
| `messages`      | Sub-collection of conversations; records all inbound/outbound messages.       |
| `actions`       | Tracks workflow steps (clarify, validate, execute, confirm) for each request. |
| `resources`     | Represents external resources (Google Sheets, Airtable, etc.).                |
| `logs`          | Stores event-level logs for transparency and auditing.                        |

---

## 3. Collections and Fields

### 3.1 Conversations Collection

| Field             | Type            | Description                                        |
| ----------------- | --------------- | -------------------------------------------------- |
| `_id`             | `string`        | Conversation ID (Thread-ID).                       |
| `participants`    | `array<object>` | List of users and the bot with metadata.           |
| `messages`        | `array<string>` | References to messages in the messages collection. |
| `current_actions` | `array<string>` | List of active or pending actions.                 |
| `status`          | `string`        | One of `active`, `archived`, or `completed`.       |
| `created_at`      | `datetime`      | Creation timestamp.                                |
| `updated_at`      | `datetime`      | Last updated timestamp.                            |

### 3.2 Messages Collection (Sub-collection under Conversations)

| Field             | Type            | Description                           |
| ----------------- | --------------- | ------------------------------------- |
| `_id`             | `string`        | Unique Message ID.                    |
| `conversation_id` | `string`        | Parent conversation reference.        |
| `sender`          | `object`        | Sender info (email, name).            |
| `recipients`      | `array<string>` | To/CC list.                           |
| `subject`         | `string`        | Email subject.                        |
| `body_text`       | `string`        | Plain text body content.              |
| `body_html`       | `string`        | HTML body content.                    |
| `attachments`     | `array<object>` | Attachment metadata.                  |
| `timestamp`       | `datetime`      | Time received/sent.                   |
| `parsed_intent`   | `object`        | LLM-generated intent data (optional). |

### 3.3 Actions Collection

| Field              | Type            | Description                                                  |
| ------------------ | --------------- | ------------------------------------------------------------ |
| `_id`              | `string`        | Action ID.                                                   |
| `conversation_id`  | `string`        | Reference to related conversation.                           |
| `step`             | `string`        | Current phase (`clarify`, `validate`, `execute`, `confirm`). |
| `resource_type`    | `string`        | Target system (e.g., Google Sheets, Airtable).               |
| `resource_ref`     | `object`        | Metadata about the specific resource.                        |
| `validation_data`  | `object`        | Data snapshot before execution.                              |
| `execution_result` | `object`        | Post-execution results or diffs.                             |
| `confirmed`        | `boolean`       | True once verified.                                          |
| `logs`             | `array<object>` | Sequential activity logs.                                    |
| `created_at`       | `datetime`      | Creation time.                                               |
| `updated_at`       | `datetime`      | Last updated time.                                           |

### 3.4 Resources Collection

| Field               | Type       | Description                                        |
| ------------------- | ---------- | -------------------------------------------------- |
| `_id`               | `string`   | Resource ID or hash.                               |
| `type`              | `string`   | Resource type (e.g., `google_sheets`, `airtable`). |
| `owner_email`       | `string`   | Associated owner.                                  |
| `metadata`          | `object`   | Schema or structure metadata.                      |
| `last_validated_at` | `datetime` | Timestamp of last validation.                      |

### 3.5 Logs Collection

| Field        | Type       | Description                                |
| ------------ | ---------- | ------------------------------------------ |
| `_id`        | `string`   | Log ID.                                    |
| `action_id`  | `string`   | Associated action reference.               |
| `event_type` | `string`   | e.g., `clarify_start`, `execute_complete`. |
| `message`    | `string`   | Description of event.                      |
| `data`       | `object`   | Optional data payload.                     |
| `timestamp`  | `datetime` | Event time.                                |

---

## 4. Indexing Strategy

- Index `conversation_id` in `messages` and `actions` for quick retrieval.
- Index `updated_at` for active conversation sorting.
- Index `owner_email` in `resources` for ownership queries.

---

## 5. Relationships

- One-to-many: Conversations → Messages.
- One-to-many: Conversations → Actions.
- Many-to-one: Actions → Resources.
- One-to-many: Actions → Logs.

---

## 6. Example Document Structure

```json
{
  "_id": "thread_12345",
  "participants": [
    { "email": "user@example.com" },
    { "email": "bot@assistant.com" }
  ],
  "messages": ["msg_1", "msg_2"],
  "current_actions": ["act_1"],
  "status": "active",
  "created_at": "2025-10-25T10:00:00Z",
  "updated_at": "2025-10-26T10:00:00Z"
}
```
