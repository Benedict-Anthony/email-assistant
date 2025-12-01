import { FULL_API_URL } from "../config";

const API_BASE_URL = FULL_API_URL;

export interface ChatMessage {
  message: string;
  google_sheets_url?: string;
}

export interface ChatResponse {
  conversation_id: string;
  message: string;
  action?: "respond" | "clarify" | "execute" | string;
  status?: string;
  needs_clarification?: boolean;
  clarification_question?: string;
  error?: boolean;
}

export interface Conversation {
  conversation_id: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  title?: string;
  active_sheet?: {
    sheet_id?: string;
    title?: string;
    url?: string;
  } | null;
}

export interface OAuth2Status {
  connected: boolean;
  user_email?: string;
  user_name?: string;
  connected_at?: string;
}

export interface Message {
  _id: string;
  sender: "user" | "assistant";
  message: string;
  timestamp: string;
  has_file?: boolean;
  file_type?: string;
  needs_clarification?: boolean;
  action?: string;
  status?: string;
  sheet_reference?: {
    source?: string;
    value?: string;
    sheet_id?: string;
    sheet_title?: string;
  } | null;
  error?: boolean;
}

export interface ConversationHistory {
  conversation_id: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  messages: Message[];
}

export interface UsageLog {
  _id: string;
  conversation_id: string;
  timestamp: string;
  status?: string;
  action?: string;
  user_message?: string;
  assistant_message?: string;
  sheet_context?: {
    sheet_id?: string;
    title?: string;
    url?: string;
    sheet_names?: string[];
  } | null;
  llm?: {
    action?: string;
    plan?: string[];
    clarification_question?: string | null;
    raw_response?: string;
    generated_code?: string;
  };
  execution_result?: {
    success?: boolean;
    output?: string | null;
    error?: string | null;
    notes?: string | null;
    code?: string | null;
  } | null;
}

export async function startConversation(): Promise<{
  conversation_id: string;
}> {
  const response = await fetch(`${API_BASE_URL}/chat/start`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Failed to start conversation");
  }

  return response.json();
}

export async function sendMessage(
  conversationId: string,
  message: string
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE_URL}/chat/${conversationId}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      message,
    }),
  });

  if (!response.ok) {
    const error = await response
      .json()
      .catch(() => ({ detail: "Unknown error" }));
    throw new Error(
      error.detail?.message || error.detail || "Failed to send message"
    );
  }

  return response.json();
}

export async function getConversations(): Promise<Conversation[]> {
  const response = await fetch(`${API_BASE_URL}/chat/list`);

  if (!response.ok) {
    throw new Error("Failed to load conversations");
  }

  return response.json();
}

export async function getConversationHistory(
  conversationId: string
): Promise<ConversationHistory> {
  const response = await fetch(
    `${API_BASE_URL}/chat/${conversationId}/history`
  );

  if (!response.ok) {
    throw new Error("Failed to load conversation history");
  }

  return response.json();
}

export async function getUsageLogs(params?: {
  limit?: number;
  conversationId?: string;
}): Promise<UsageLog[]> {
  const query = new URLSearchParams();
  if (params?.limit) {
    query.set("limit", params.limit.toString());
  }
  if (params?.conversationId) {
    query.set("conversation_id", params.conversationId);
  }
  const qs = query.toString();
  const response = await fetch(
    `${API_BASE_URL}/admin/usage${qs ? `?${qs}` : ""}`
  );
  if (!response.ok) {
    throw new Error("Failed to load usage logs");
  }
  return response.json();
}

export async function getUsageLog(logId: string): Promise<UsageLog> {
  const response = await fetch(`${API_BASE_URL}/admin/usage/${logId}`);
  if (!response.ok) {
    throw new Error("Failed to load usage log details");
  }
  return response.json();
}

export async function deleteConversation(
  conversationId: string
): Promise<{ success: boolean; message: string }> {
  const response = await fetch(`${API_BASE_URL}/chat/${conversationId}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error("Failed to delete conversation");
  }

  return response.json();
}

// OAuth2 functions
export async function initiateOAuth2(
  conversationId?: string
): Promise<void> {
  const params = new URLSearchParams();
  if (conversationId) {
    params.append("conversation_id", conversationId);
  }
  const url = `${API_BASE_URL}/oauth2/authorize?${params.toString()}`;
  // Redirect to OAuth2 authorization URL
  window.location.href = url;
}

export async function getOAuth2Status(
  conversationId?: string
): Promise<OAuth2Status> {
  const params = new URLSearchParams();
  if (conversationId) {
    params.append("conversation_id", conversationId);
  }
  const url = `${API_BASE_URL}/oauth2/status?${params.toString()}`;
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error("Failed to get OAuth2 status");
  }
  return response.json();
}

export async function revokeOAuth2(
  conversationId?: string
): Promise<{ success: boolean; message: string }> {
  const params = new URLSearchParams();
  if (conversationId) {
    params.append("conversation_id", conversationId);
  }
  const url = `${API_BASE_URL}/oauth2/revoke?${params.toString()}`;
  const response = await fetch(url, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error("Failed to revoke OAuth2 connection");
  }
  return response.json();
}
