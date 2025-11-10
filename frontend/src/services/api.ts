const API_BASE_URL = "/api/v1";

export interface ChatMessage {
  message: string;
  google_sheets_url?: string;
}

export interface ChatResponse {
  conversation_id: string;
  message: string;
  action?: "respond" | "clarify" | "execute" | string;
  needs_clarification?: boolean;
  clarification_question?: string;
  execution?: {
    success: boolean;
    output?: string | null;
    error?: string | null;
    notes?: string | null;
  } | null;
  plan?: string[] | null;
  error?: boolean;
}

export interface Conversation {
  conversation_id: string;
  created_at: string;
  updated_at: string;
  message_count: number;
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
  plan?: string[] | null;
  execution?: {
    success: boolean;
    output?: string | null;
    error?: string | null;
    notes?: string | null;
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
  message: string,
  googleSheetsUrl?: string
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE_URL}/chat/${conversationId}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      message,
      google_sheets_url: googleSheetsUrl || undefined,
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
