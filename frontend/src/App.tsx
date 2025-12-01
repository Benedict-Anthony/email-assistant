import { useState, useEffect } from "react";
import { useParams, useNavigate, Routes, Route } from "react-router-dom";
import ChatInterface from "./components/ChatInterface";
import AdminPanel from "./components/AdminPanel";
import ConversationList from "./components/ConversationList";
import OAuth2Callback from "./components/OAuth2Callback";
import { getConversations, startConversation, type Conversation } from "./services/api";
import { MessageSquare, Plus, Sparkles, Menu, X, Shield } from "lucide-react";

// Re-export Conversation type for components that import from App
export type { Conversation };

function App() {
  const { conversationId } = useParams<{ conversationId?: string }>();
  const navigate = useNavigate();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [currentConversationId, setCurrentConversationId] = useState<
    string | null
  >(conversationId || null);
  const [loading, setLoading] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [viewMode, setViewMode] = useState<"chat" | "admin">("chat");

  useEffect(() => {
    loadConversations();
  }, []);

  useEffect(() => {
    if (conversationId && conversationId !== currentConversationId) {
      setCurrentConversationId(conversationId);
    } else if (!conversationId && currentConversationId) {
      setCurrentConversationId(null);
    }
  }, [conversationId]);

  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth >= 1024) {
        setSidebarOpen(false);
      }
    };

    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, []);

  useEffect(() => {
    if (sidebarOpen) {
      document.body.style.overflow = "hidden";
    } else {
      document.body.style.overflow = "";
    }

    return () => {
      document.body.style.overflow = "";
    };
  }, [sidebarOpen]);

  const loadConversations = async () => {
    try {
      const data = await getConversations();
      setConversations(data);
    } catch (error) {
      console.error("Failed to load conversations:", error);
    } finally {
      setLoading(false);
    }
  };

  const handleNewConversation = async () => {
    try {
      const data = await startConversation();
      setCurrentConversationId(data.conversation_id);
      navigate(`/chat/${data.conversation_id}`);
      await loadConversations();
    } catch (error) {
      console.error("Failed to start conversation:", error);
    }
  };

  const handleSelectConversation = (conversationId: string) => {
    setCurrentConversationId(conversationId);
    navigate(`/chat/${conversationId}`);
    setSidebarOpen(false); // Close sidebar on mobile after selection
  };

  const activeConversation = conversations.find(
    (conv) => conv.conversation_id === currentConversationId
  );

  return (
    <div className="min-h-screen bg-linear-to-br from-slate-50 via-blue-50 to-indigo-50">
      {/* Navbar */}
      <nav className="bg-white/80 backdrop-blur-xl shadow-lg border-b border-slate-200/60 sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 sm:py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 sm:gap-3">
              {/* Mobile Menu Button */}
              <button
                onClick={() => setSidebarOpen(!sidebarOpen)}
                className="lg:hidden p-2 rounded-lg hover:bg-slate-100 transition-colors"
                aria-label="Toggle sidebar"
              >
                {sidebarOpen ? (
                  <X className="w-5 h-5 text-slate-700" />
                ) : (
                  <Menu className="w-5 h-5 text-slate-700" />
                )}
              </button>
              <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-xl bg-linear-to-br from-blue-500 to-indigo-600 flex items-center justify-center shadow-lg">
                <MessageSquare className="w-4 h-4 sm:w-5 sm:h-5 text-white" />
              </div>
              <div className="hidden sm:block">
                <h1 className="text-lg sm:text-xl font-bold text-slate-800">
                  Email Assistant
                </h1>
                <p className="text-xs text-slate-500">
                  AI-powered spreadsheet helper
                </p>
              </div>
              <div className="sm:hidden">
                <h1 className="text-base font-bold text-slate-800">
                  Email Assistant
                </h1>
              </div>
            </div>
            <button
              onClick={handleNewConversation}
              className="px-3 py-2 sm:px-4 sm:py-2 rounded-xl bg-linear-to-r from-blue-500 to-indigo-600 text-white font-semibold shadow-md hover:shadow-lg hover:scale-105 active:scale-95 transition-all flex items-center gap-2 text-sm sm:text-base"
              disabled={viewMode === "admin"}
            >
              <Plus className="w-4 h-4" />
              <span className="hidden sm:inline">New Chat</span>
            </button>
            <button
              onClick={() =>
                setViewMode((prev) => (prev === "chat" ? "admin" : "chat"))
              }
              className={`px-3 py-2 sm:px-4 sm:py-2 rounded-xl font-semibold shadow-md hover:shadow-lg hover:scale-105 active:scale-95 transition-all flex items-center gap-2 text-sm sm:text-base ${
                viewMode === "admin"
                  ? "bg-slate-900 text-white"
                  : "bg-white text-slate-700 border border-slate-200"
              }`}
            >
              <Shield className="w-4 h-4" />
              <span className="hidden sm:inline">
                {viewMode === "admin" ? "Admin Mode" : "Admin Console"}
              </span>
              <span className="sm:hidden">{viewMode === "admin" ? "Admin" : "User"}</span>
            </button>
          </div>
        </div>
      </nav>

      {/* Mobile Sidebar Overlay */}
      {sidebarOpen && (
        <div
          className="lg:hidden fixed inset-0 bg-black/50 z-40 transition-opacity"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-3 sm:px-4 md:px-6 py-3 sm:py-4 md:py-6">
        {viewMode === "chat" ? (
          <div className="flex flex-col lg:flex-row gap-3 sm:gap-4 md:gap-6 min-h-[calc(100vh-4rem)] sm:min-h-[calc(100vh-5rem)] md:min-h-[calc(100vh-6rem)] lg:h-[calc(100vh-6rem)]">
            {/* Sidebar - Desktop */}
            <div className="hidden lg:flex lg:w-80 lg:shrink-0 lg:overflow-hidden">
              <ConversationList
                conversations={conversations}
                currentConversationId={currentConversationId}
                onSelectConversation={handleSelectConversation}
                onNewConversation={handleNewConversation}
                onDeleteConversation={loadConversations}
                loading={loading}
              />
            </div>

            {/* Sidebar - Mobile Drawer */}
            <div
              className={`lg:hidden fixed inset-y-0 left-0 z-50 w-80 bg-white shadow-2xl transform transition-transform duration-300 ease-in-out ${
                sidebarOpen ? "translate-x-0" : "-translate-x-full"
              }`}
              style={{ top: "4rem" }}
            >
              <ConversationList
                conversations={conversations}
                currentConversationId={currentConversationId}
                onSelectConversation={handleSelectConversation}
                onNewConversation={handleNewConversation}
                onDeleteConversation={loadConversations}
                loading={loading}
              />
            </div>

            {/* Chat Area */}
            <div className="flex-1 min-w-0 w-full">
              <Routes>
                <Route
                  path="/chat/:conversationId"
                  element={
                    currentConversationId ? (
                      <ChatInterface
                        conversationId={currentConversationId}
                        onConversationUpdate={loadConversations}
                        activeSheet={activeConversation?.active_sheet || null}
                        onDeleteConversation={async () => {
                          setCurrentConversationId(null);
                          navigate("/");
                          await loadConversations();
                        }}
                      />
                    ) : null
                  }
                />
                <Route
                  path="/oauth2/callback"
                  element={<OAuth2Callback />}
                />
                <Route
                  path="/"
                  element={
                    <div className="h-full flex items-center justify-center p-4">
                  <div className="bg-white rounded-xl sm:rounded-2xl shadow-2xl border border-slate-200 p-6 sm:p-8 md:p-12 max-w-2xl w-full">
                    <div className="text-center">
                      {/* Icon */}
                      <div className="relative inline-flex mb-4 sm:mb-6">
                        <div className="w-16 h-16 sm:w-20 sm:h-20 md:w-24 md:h-24 rounded-xl sm:rounded-2xl bg-linear-to-br from-blue-100 to-indigo-100 flex items-center justify-center shadow-xl">
                          <MessageSquare className="w-8 h-8 sm:w-10 sm:h-10 md:w-12 md:h-12 text-blue-600" />
                        </div>
                        <div className="absolute -top-1 -right-1 sm:-top-2 sm:-right-2 w-6 h-6 sm:w-8 sm:h-8 rounded-full bg-linear-to-br from-yellow-400 to-orange-500 flex items-center justify-center shadow-lg animate-pulse">
                          <Sparkles className="w-3 h-3 sm:w-4 sm:h-4 text-white" />
                        </div>
                      </div>

                      {/* Heading */}
                      <h2 className="text-2xl sm:text-3xl md:text-4xl font-bold text-slate-800 mb-2 sm:mb-3">
                        Welcome to Email Assistant
                      </h2>
                      <p className="text-sm sm:text-base md:text-lg text-slate-600 mb-6 sm:mb-8 leading-relaxed max-w-lg mx-auto">
                        Share your Google Sheet and talk to your personal
                        companion. I will log your daily habits, workouts, and
                        health notes automatically.
                      </p>

                      {/* Features Grid */}
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 sm:gap-4 mb-6 sm:mb-8">
                        <div className="p-3 sm:p-4 rounded-xl bg-blue-50 border border-blue-100">
                          <div className="text-xl sm:text-2xl mb-1 sm:mb-2">
                            📊
                          </div>
                          <h3 className="font-semibold text-slate-800 text-xs sm:text-sm mb-1">
                            Smart Logs
                          </h3>
                          <p className="text-xs text-slate-600">
                            Capture health & habit updates
                          </p>
                        </div>
                        <div className="p-3 sm:p-4 rounded-xl bg-indigo-50 border border-indigo-100">
                          <div className="text-xl sm:text-2xl mb-1 sm:mb-2">
                            ✨
                          </div>
                          <h3 className="font-semibold text-slate-800 text-xs sm:text-sm mb-1">
                            Adaptive Sheets
                          </h3>
                          <p className="text-xs text-slate-600">
                            Columns appear when you need them
                          </p>
                        </div>
                        <div className="p-3 sm:p-4 rounded-xl bg-purple-50 border border-purple-100">
                          <div className="text-xl sm:text-2xl mb-1 sm:mb-2">
                            🤖
                          </div>
                          <h3 className="font-semibold text-slate-800 text-xs sm:text-sm mb-1">
                            Companion Mode
                          </h3>
                          <p className="text-xs text-slate-600">
                            Friendly check-ins and reminders
                          </p>
                        </div>
                      </div>

                      {/* CTA Button */}
                      <button
                        onClick={handleNewConversation}
                        className="px-6 py-3 sm:px-8 sm:py-4 rounded-xl bg-linear-to-r from-blue-500 to-indigo-600 text-white font-semibold shadow-xl hover:shadow-2xl hover:scale-105 active:scale-95 transition-all flex items-center gap-2 sm:gap-3 mx-auto text-base sm:text-lg"
                        disabled={loading}
                      >
                        <Plus className="w-4 h-4 sm:w-5 sm:h-5" />
                        <span className="hidden sm:inline">
                          Start New Conversation
                        </span>
                        <span className="sm:hidden">New Chat</span>
                      </button>

                      {/* Help Text */}
                      <p className="mt-4 sm:mt-6 text-xs sm:text-sm text-slate-500 px-4">
                        💡 Tip: Just paste your Google Sheet link in the chat—no
                        extra fields needed.
                      </p>
                    </div>
                  </div>
                </div>
                  }
                />
              </Routes>
            </div>
          </div>
        ) : (
          <AdminPanel />
        )}
      </div>
    </div>
  );
}

export default App;
