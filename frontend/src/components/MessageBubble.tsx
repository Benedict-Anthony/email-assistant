import type { ReactNode } from "react";
import { type Message } from "../services/api";
import {
  Lightbulb,
  FileSpreadsheet,
  User,
  CheckCircle2,
  AlertTriangle,
  XCircle,
} from "lucide-react";

interface MessageBubbleProps {
  message: Message;
}

export default function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.sender === "user";
  const isError = message.error;
  const status = message.status;

  const statusStyles: Record<
    string,
    { label: string; tone: string; icon: ReactNode }
  > = {
    success: {
      label: "Logged successfully",
      tone: "bg-emerald-50 text-emerald-700 border border-emerald-100",
      icon: <CheckCircle2 className="w-3.5 h-3.5" />,
    },
    warning: {
      label: "Logged with notes",
      tone: "bg-amber-50 text-amber-700 border border-amber-100",
      icon: <AlertTriangle className="w-3.5 h-3.5" />,
    },
    error: {
      label: "Action failed",
      tone: "bg-red-50 text-red-700 border border-red-100",
      icon: <XCircle className="w-3.5 h-3.5" />,
    },
    needs_clarification: {
      label: "Needs clarification",
      tone: "bg-amber-50 text-amber-700 border border-amber-100",
      icon: <AlertTriangle className="w-3.5 h-3.5" />,
    },
    needs_sheet: {
      label: "Sheet required",
      tone: "bg-blue-50 text-blue-700 border border-blue-100",
      icon: <FileSpreadsheet className="w-3.5 h-3.5" />,
    },
  };

  const statusMeta = status ? statusStyles[status] : undefined;

  return (
    <div
      className={`flex ${
        isUser ? "justify-end" : "justify-start"
      } gap-2 sm:gap-3 group`}
    >
      {!isUser && (
        <div className="shrink-0">
          <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-lg sm:rounded-xl bg-linear-to-br from-blue-500 to-indigo-600 flex items-center justify-center shadow-lg group-hover:shadow-xl transition-shadow">
            <Lightbulb className="w-4 h-4 sm:w-5 sm:h-5 text-white" />
          </div>
        </div>
      )}

      <div
        className={`flex flex-col ${
          isUser ? "items-end" : "items-start"
        } max-w-[85%] sm:max-w-[80%] md:max-w-[75%]`}
      >
        <div className="flex items-center gap-1.5 sm:gap-2 mb-1.5 sm:mb-2 px-1">
          <span className="text-xs sm:text-sm font-semibold text-slate-700">
            {isUser ? "You" : "AI Assistant"}
          </span>
          <span className="text-xs text-slate-400">
            {new Date(message.timestamp).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}
          </span>
        </div>

        <div
          className={`rounded-xl sm:rounded-2xl px-3 py-2 sm:px-4 sm:py-3 shadow-md transition-all group-hover:shadow-lg space-y-3 ${
            isError
              ? "bg-red-50 border border-red-200 text-red-800"
              : isUser
              ? "bg-linear-to-br from-blue-500 to-indigo-600 text-white"
              : "bg-white border border-slate-200 text-slate-800"
          }`}
        >
          <div className="whitespace-pre-wrap leading-relaxed text-sm sm:text-[15px]">
            {message.message}
          </div>

          {message.has_file && message.file_type && (
            <div
              className={`inline-flex items-center gap-1 sm:gap-1.5 mt-2 sm:mt-3 px-2 sm:px-3 py-0.5 sm:py-1 rounded-full text-xs font-medium ${
                isUser
                  ? "bg-white/20 text-white"
                  : "bg-blue-50 text-blue-700 border border-blue-200"
              }`}
            >
              <FileSpreadsheet className="w-2.5 h-2.5 sm:w-3 sm:h-3" />
              <span className="hidden sm:inline">
                {message.file_type === "google_sheets"
                  ? "Google Sheet"
                  : message.file_type}
              </span>
              <span className="sm:hidden">Sheet</span>
            </div>
          )}

          {statusMeta && !isUser && (
            <div
              className={`inline-flex items-center gap-2 mt-2 text-xs font-semibold px-3 py-1 rounded-full ${statusMeta.tone}`}
            >
              {statusMeta.icon}
              {statusMeta.label}
            </div>
          )}

          {isUser && message.sheet_reference?.value && (
            <div
              className={`inline-flex items-center gap-1 mt-2 text-[11px] px-2 py-1 rounded ${
                isUser
                  ? "bg-white/20 text-white"
                  : "bg-slate-100 text-slate-600 border border-slate-200"
              }`}
            >
              <FileSpreadsheet className="w-3 h-3" />
              Linked sheet detected
            </div>
          )}
        </div>

        {message.needs_clarification && (
          <div className="mt-1.5 sm:mt-2 px-1">
            <span className="inline-flex items-center gap-1 px-2 sm:px-2.5 py-0.5 sm:py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-700 border border-amber-200">
              <span className="hidden sm:inline">⚠️</span>
              <span className="sm:hidden">⚠</span>
              <span className="hidden sm:inline">Needs clarification</span>
              <span className="sm:hidden">Needs info</span>
            </span>
          </div>
        )}
      </div>

      {isUser && (
        <div className="shrink-0">
          <div className="w-8 h-8 sm:w-10 sm:h-10 rounded-lg sm:rounded-xl bg-linear-to-br from-purple-500 to-pink-600 flex items-center justify-center shadow-lg group-hover:shadow-xl transition-shadow">
            <User className="w-4 h-4 sm:w-5 sm:h-5 text-white" />
          </div>
        </div>
      )}
    </div>
  );
}
