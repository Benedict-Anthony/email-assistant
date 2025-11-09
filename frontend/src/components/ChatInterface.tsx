import { useState, useEffect, useRef } from "react";
import {
  sendMessage,
  getConversationHistory,
  type Message,
} from "../services/api";
import MessageBubble from "./MessageBubble";
import CodePreview from "./CodePreview";
import {
  MessageSquare,
  Lightbulb,
  Loader2,
  Send,
  FileSpreadsheet,
} from "lucide-react";

interface ChatInterfaceProps {
  conversationId: string;
  onConversationUpdate: () => void;
}

export default function ChatInterface({
  conversationId,
  onConversationUpdate,
}: ChatInterfaceProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [sheetsUrl, setSheetsUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    loadHistory();
  }, [conversationId]);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  const loadHistory = async () => {
    try {
      setLoadingHistory(true);
      const history = await getConversationHistory(conversationId);
      setMessages(history.messages);
    } catch (error) {
      console.error("Failed to load history:", error);
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleSubmit = async (e?: React.FormEvent) => {
    if (e) {
      e.preventDefault();
    }
    if (!input.trim() || loading) return;

    const userMessage = input.trim();
    const sheetsUrlValue = sheetsUrl.trim() || undefined;

    // Add user message immediately
    const newUserMessage: Message = {
      _id: `temp_${Date.now()}`,
      sender: "user",
      message: userMessage,
      timestamp: new Date().toISOString(),
      has_file: !!sheetsUrlValue,
      file_type: sheetsUrlValue ? "google_sheets" : undefined,
    };

    setMessages((prev) => [...prev, newUserMessage]);
    setInput("");
    setSheetsUrl("");
    setLoading(true);

    try {
      const response = await sendMessage(
        conversationId,
        userMessage,
        sheetsUrlValue
      );

      // Add assistant response
      const assistantMessage: Message = {
        _id: `msg_${Date.now()}`,
        sender: "assistant",
        message: response.message,
        timestamp: new Date().toISOString(),
        code_preview: response.code_preview,
        needs_clarification: response.needs_clarification,
        error: response.error,
      };

      setMessages((prev) => [...prev, assistantMessage]);
      onConversationUpdate();
    } catch (error) {
      const errorMessage: Message = {
        _id: `error_${Date.now()}`,
        sender: "assistant",
        message: `Error: ${
          error instanceof Error ? error.message : "Failed to send message"
        }`,
        timestamp: new Date().toISOString(),
        error: true,
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  if (loadingHistory) {
    return (
      <div className="flex-1 flex items-center justify-center bg-linear-to-br from-slate-50 to-slate-100 rounded-2xl shadow-2xl border border-slate-200">
        <div className="text-center">
          <Loader2 className="w-8 h-8 text-blue-600 animate-spin mx-auto mb-4" />
          <p className="text-slate-600">Loading conversation...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col bg-linear-to-br from-slate-50 to-slate-100 rounded-xl sm:rounded-2xl shadow-2xl border border-slate-200 overflow-hidden h-full">
      {/* Header */}
      <div className="px-3 sm:px-4 md:px-6 py-3 sm:py-4 bg-white border-b border-slate-200 shadow-sm shrink-0">
        <div className="flex items-center gap-2 sm:gap-3">
          <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-lg sm:rounded-xl bg-linear-to-br from-blue-500 to-indigo-600 flex items-center justify-center shadow-md">
            <MessageSquare className="w-4 h-4 sm:w-5 sm:h-5 text-white" />
          </div>
          <div>
            <h2 className="text-base sm:text-lg md:text-xl font-bold text-slate-800">
              AI Chat
            </h2>
            <p className="text-xs text-slate-500 hidden sm:block">
              Ask me anything
            </p>
          </div>
        </div>
      </div>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto px-3 sm:px-4 md:px-6 py-4 sm:py-6 space-y-4 sm:space-y-6 min-h-0">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center px-4">
            <div className="w-16 h-16 sm:w-20 sm:h-20 rounded-xl sm:rounded-2xl bg-linear-to-br from-blue-100 to-indigo-100 flex items-center justify-center mb-3 sm:mb-4 shadow-lg">
              <MessageSquare className="w-8 h-8 sm:w-10 sm:h-10 text-blue-600" />
            </div>
            <h3 className="text-lg sm:text-xl font-semibold text-slate-800 mb-2">
              Start a conversation
            </h3>
            <p className="text-sm sm:text-base text-slate-500 max-w-sm">
              Ask questions, get insights, or just chat. I'm here to help!
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <div
              key={message._id}
              className="animate-in fade-in slide-in-from-bottom-4 duration-300"
            >
              <MessageBubble message={message} />
              {message.code_preview && (
                <div className="mt-3 sm:mt-4 ml-0 sm:ml-12 md:ml-14">
                  <CodePreview code={message.code_preview} />
                </div>
              )}
            </div>
          ))
        )}

        {loading && (
          <div className="flex justify-start gap-2 sm:gap-3 animate-in fade-in slide-in-from-bottom-4 duration-300">
            <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-lg sm:rounded-xl bg-linear-to-br from-blue-500 to-indigo-600 flex items-center justify-center shadow-lg shrink-0">
              <Lightbulb className="w-4 h-4 sm:w-5 sm:h-5 text-white" />
            </div>
            <div className="rounded-xl sm:rounded-2xl px-4 py-3 sm:px-5 sm:py-4 bg-white border border-slate-200 shadow-md">
              <Loader2 className="w-4 h-4 sm:w-5 sm:h-5 text-blue-600 animate-spin" />
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="px-3 sm:px-4 md:px-6 py-3 sm:py-4 md:py-5 bg-white border-t border-slate-200 shadow-lg shrink-0">
        <form onSubmit={handleSubmit} className="space-y-2 sm:space-y-3">
          {/* Google Sheets URL Input */}
          <div className="relative">
            <FileSpreadsheet className="absolute left-2.5 sm:left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 sm:w-4 sm:h-4 text-slate-400" />
            <input
              type="text"
              placeholder="Google Sheets URL (optional)"
              className="w-full pl-9 sm:pl-10 pr-3 sm:pr-4 py-2 sm:py-2.5 rounded-lg sm:rounded-xl border border-slate-200 bg-slate-50 text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all placeholder:text-slate-400"
              value={sheetsUrl}
              onChange={(e) => setSheetsUrl(e.target.value)}
              disabled={loading}
            />
          </div>

          {/* Message Input */}
          <div className="flex gap-2">
            <input
              type="text"
              placeholder="Type your message..."
              className="flex-1 px-3 sm:px-4 py-2.5 sm:py-3 rounded-lg sm:rounded-xl border border-slate-200 bg-slate-50 text-sm sm:text-base focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent transition-all placeholder:text-slate-400"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSubmit(e);
                }
              }}
              disabled={loading}
            />
            <button
              type="button"
              onClick={() => handleSubmit()}
              className="px-4 py-2.5 sm:px-6 sm:py-3 rounded-lg sm:rounded-xl bg-linear-to-r from-blue-500 to-indigo-600 text-white font-semibold shadow-lg hover:shadow-xl hover:scale-105 active:scale-95 transition-all disabled:opacity-50 disabled:cursor-not-allowed disabled:hover:scale-100 flex items-center gap-1.5 sm:gap-2 text-sm sm:text-base shrink-0"
              disabled={loading || !input.trim()}
            >
              {loading ? (
                <Loader2 className="w-4 h-4 sm:w-5 sm:h-5 animate-spin" />
              ) : (
                <>
                  <Send className="w-4 h-4 sm:w-5 sm:h-5" />
                  <span className="hidden sm:inline">Send</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
