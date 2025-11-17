import { type Conversation } from "../App";
import { MessageSquare, Plus, Trash2 } from "lucide-react";
import { deleteConversation } from "../services/api";

interface ConversationListProps {
  conversations: Conversation[];
  currentConversationId: string | null;
  onSelectConversation: (conversationId: string) => void;
  onNewConversation: () => void;
  onDeleteConversation: () => void;
  loading: boolean;
}

export default function ConversationList({
  conversations,
  currentConversationId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  loading,
}: ConversationListProps) {
  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));

    if (days === 0) return "Today";
    if (days === 1) return "Yesterday";
    if (days < 7) return `${days} days ago`;
    return date.toLocaleDateString();
  };

  return (
    <div className="w-full lg:w-80 flex flex-col bg-white rounded-xl sm:rounded-2xl shadow-2xl border border-slate-200 overflow-hidden lg:h-full lg:max-h-full">
      {/* Header */}
      <div className="px-4 sm:px-5 py-4 sm:py-5 border-b border-slate-200 bg-linear-to-br from-slate-50 to-white shrink-0">
        <div className="flex items-center gap-2 sm:gap-3 mb-3 sm:mb-4">
          <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-lg sm:rounded-xl bg-linear-to-br from-purple-500 to-pink-600 flex items-center justify-center shadow-md">
            <MessageSquare className="w-4 h-4 sm:w-5 sm:h-5 text-white" />
          </div>
          <div>
            <h2 className="text-base sm:text-lg font-bold text-slate-800">
              Conversations
            </h2>
            <p className="text-xs text-slate-500">
              {conversations.length}{" "}
              {conversations.length === 1 ? "chat" : "chats"}
            </p>
          </div>
        </div>
        <button
          onClick={onNewConversation}
          className="w-full px-3 sm:px-4 py-2 sm:py-2.5 rounded-lg sm:rounded-xl bg-linear-to-r from-blue-500 to-indigo-600 text-white font-semibold shadow-md hover:shadow-lg hover:scale-105 active:scale-95 transition-all flex items-center justify-center gap-2 text-sm sm:text-base"
        >
          <Plus className="w-3.5 h-3.5 sm:w-4 sm:h-4" />
          New Chat
        </button>
      </div>

      {/* Conversations List */}
      <div className="flex-1 overflow-y-auto p-2 sm:p-3 min-h-0">
        {loading ? (
          <div className="flex justify-center items-center py-8">
            <div className="w-5 h-5 sm:w-6 sm:h-6 border-2 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
          </div>
        ) : conversations.length === 0 ? (
          <div className="text-center py-8 sm:py-12 px-4">
            <div className="w-12 h-12 sm:w-16 sm:h-16 rounded-xl sm:rounded-2xl bg-linear-to-br from-slate-100 to-slate-200 flex items-center justify-center mx-auto mb-2 sm:mb-3 shadow-md">
              <MessageSquare className="w-6 h-6 sm:w-8 sm:h-8 text-slate-400" />
            </div>
            <p className="text-xs sm:text-sm text-slate-500 font-medium">
              No conversations yet
            </p>
            <p className="text-xs text-slate-400 mt-1">
              Start a new chat to begin
            </p>
          </div>
        ) : (
          <div className="space-y-1.5 sm:space-y-2">
            {conversations.map((conv) => {
              const isActive = currentConversationId === conv.conversation_id;
              return (
                <div
                  key={conv.conversation_id}
                  className={`w-full p-2.5 sm:p-3 rounded-lg sm:rounded-xl transition-all group ${
                    isActive
                      ? "bg-linear-to-r from-blue-500 to-indigo-600 text-white shadow-lg"
                      : "hover:bg-slate-50 text-slate-700"
                  }`}
                >
                  <div className="flex items-center gap-2 sm:gap-3">
                    <button
                      onClick={() => onSelectConversation(conv.conversation_id)}
                      className="flex-1 flex items-center gap-2 sm:gap-3 text-left min-w-0"
                    >
                      <div
                        className={`w-8 h-8 sm:w-10 sm:h-10 rounded-md sm:rounded-lg flex items-center justify-center font-bold text-xs shadow-md transition-all shrink-0 ${
                          isActive
                            ? "bg-white/20 text-white"
                            : "bg-linear-to-br from-blue-100 to-indigo-100 text-blue-700"
                        }`}
                      >
                        {conv.conversation_id.slice(-2).toUpperCase()}
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="font-semibold text-xs sm:text-sm truncate">
                          {conv.title || `Chat ${conv.conversation_id.slice(-6)}`}
                        </div>
                        <div
                          className={`text-xs mt-0.5 ${
                            isActive ? "text-white/80" : "text-slate-500"
                          }`}
                        >
                          {formatDate(conv.updated_at)} • {conv.message_count}{" "}
                          {conv.message_count === 1 ? "msg" : "msgs"}
                        </div>
                        {conv.active_sheet?.title && (
                          <div
                            className={`text-[11px] mt-0.5 truncate ${
                              isActive ? "text-white/70" : "text-slate-400"
                            }`}
                          >
                            📄 {conv.active_sheet.title}
                          </div>
                        )}
                      </div>
                    </button>
                    <button
                      onClick={async (e) => {
                        e.stopPropagation();
                        if (
                          confirm(
                            "Are you sure you want to delete this conversation? This action cannot be undone."
                          )
                        ) {
                          try {
                            await deleteConversation(conv.conversation_id);
                            onDeleteConversation();
                          } catch (error) {
                            console.error("Failed to delete conversation:", error);
                            alert("Failed to delete conversation. Please try again.");
                          }
                        }
                      }}
                      className={`p-1.5 sm:p-2 rounded-lg transition-all shrink-0 opacity-0 group-hover:opacity-100 ${
                        isActive
                          ? "hover:bg-white/20 text-white"
                          : "hover:bg-red-50 text-red-600"
                      }`}
                      title="Delete conversation"
                    >
                      <Trash2 className="w-3.5 h-3.5 sm:w-4 sm:h-4" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
