import { useState, useEffect } from "react";
import {
  getUsageLogs,
  getUsageLog,
  type UsageLog,
} from "../services/api";
import {
  RefreshCcw,
  Shield,
  Activity,
  ClipboardList,
  Database,
  Loader2,
} from "lucide-react";

function formatDate(value?: string) {
  if (!value) return "Unknown";
  return new Date(value).toLocaleString();
}

const statusColors: Record<
  string,
  { badge: string; text: string; bg: string; border: string }
> = {
  success: {
    badge: "bg-emerald-100 text-emerald-700",
    text: "text-emerald-600",
    bg: "bg-emerald-50/60",
    border: "border-emerald-100",
  },
  warning: {
    badge: "bg-amber-100 text-amber-700",
    text: "text-amber-600",
    bg: "bg-amber-50/60",
    border: "border-amber-100",
  },
  error: {
    badge: "bg-red-100 text-red-700",
    text: "text-red-600",
    bg: "bg-red-50/60",
    border: "border-red-100",
  },
  needs_clarification: {
    badge: "bg-amber-100 text-amber-700",
    text: "text-amber-600",
    bg: "bg-amber-50/60",
    border: "border-amber-100",
  },
  needs_sheet: {
    badge: "bg-blue-100 text-blue-700",
    text: "text-blue-600",
    bg: "bg-blue-50/60",
    border: "border-blue-100",
  },
  info: {
    badge: "bg-slate-100 text-slate-600",
    text: "text-slate-600",
    bg: "bg-slate-50/60",
    border: "border-slate-100",
  },
};

export default function AdminPanel() {
  const [logs, setLogs] = useState<UsageLog[]>([]);
  const [selectedLog, setSelectedLog] = useState<UsageLog | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [conversationFilter, setConversationFilter] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loadLogs = async (conversationId?: string) => {
    try {
      setLoading(true);
      const data = await getUsageLogs({
        limit: 100,
        conversationId: conversationId || undefined,
      });
      setLogs(data);
      setSelectedLog(null);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to fetch usage logs"
      );
    } finally {
      setLoading(false);
    }
  };

  const loadLogDetail = async (logId: string) => {
    try {
      setDetailLoading(true);
      const detail = await getUsageLog(logId);
      setSelectedLog(detail);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load log details"
      );
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    loadLogs();
  }, []);

  return (
    <div className="bg-white rounded-xl sm:rounded-2xl shadow-2xl border border-slate-200 p-4 sm:p-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 mb-4">
        <div>
          <div className="flex items-center gap-2 text-slate-800">
            <div className="w-10 h-10 rounded-xl bg-linear-to-br from-slate-900 to-slate-700 text-white flex items-center justify-center shadow-lg">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-xl font-bold">Admin Usage Console</h2>
              <p className="text-xs text-slate-500">
                Monitor reasoning, execution and sheet activity
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2">
          <input
            type="text"
            placeholder="Filter by conversation id"
            className="px-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            value={conversationFilter}
            onChange={(e) => setConversationFilter(e.target.value)}
          />
          <button
            onClick={() =>
              loadLogs(conversationFilter.trim() || undefined)
            }
            className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-linear-to-r from-blue-500 to-indigo-600 text-white text-sm font-semibold shadow-md hover:shadow-lg"
          >
            <RefreshCcw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="col-span-1 lg:col-span-1">
          <div className="bg-slate-50 rounded-xl border border-slate-200 h-full">
            <div className="flex items-center justify-between px-4 py-3 border-b border-slate-200">
              <div className="flex items-center gap-2 text-slate-700 font-semibold text-sm">
                <ClipboardList className="w-4 h-4" />
                Activity Stream
              </div>
              {loading && <Loader2 className="w-4 h-4 text-slate-400 animate-spin" />}
            </div>
            <div className="max-h-[70vh] overflow-y-auto divide-y divide-slate-200">
              {logs.map((log) => {
                const status = log.status || "info";
                const style = statusColors[status] || statusColors.info;
                return (
                  <button
                    key={log._id}
                    onClick={() => loadLogDetail(log._id)}
                    className={`w-full text-left px-4 py-3 hover:bg-white transition ${
                      selectedLog?._id === log._id ? "bg-white" : ""
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span
                        className={`text-xs font-semibold px-2 py-0.5 rounded-full ${style.badge}`}
                      >
                        {status.replace("_", " ")}
                      </span>
                      <span className="text-[11px] text-slate-400">
                        {formatDate(log.timestamp)}
                      </span>
                    </div>
                    <div className="mt-2 text-sm font-semibold text-slate-800 truncate">
                      {log.assistant_message || "Assistant response"}
                    </div>
                    <div className="text-xs text-slate-500 truncate">
                      Conversation: {log.conversation_id}
                    </div>
                  </button>
                );
              })}
              {!loading && logs.length === 0 && (
                <div className="px-4 py-6 text-center text-sm text-slate-500">
                  No usage logs found
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="col-span-1 lg:col-span-2">
          <div className="bg-slate-50 rounded-xl border border-slate-200 h-full p-4">
            {detailLoading && (
              <div className="flex items-center gap-2 text-slate-500 text-sm">
                <Loader2 className="w-4 h-4 animate-spin" />
                Loading details...
              </div>
            )}
            {!detailLoading && !selectedLog && (
              <div className="flex flex-col items-center justify-center h-full text-center text-slate-500 gap-3">
                <Database className="w-10 h-10 text-slate-300" />
                <div className="text-sm">
                  Select an activity to inspect its reasoning trail.
                </div>
              </div>
            )}
            {!detailLoading && selectedLog && (
              <div className="space-y-4">
                <div className="flex flex-col gap-1">
                  <div className="text-xs uppercase tracking-wide text-slate-500">
                    Conversation
                  </div>
                  <div className="font-semibold text-slate-800">
                    {selectedLog.conversation_id}
                  </div>
                  <div className="text-xs text-slate-500">
                    {formatDate(selectedLog.timestamp)}
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div className="rounded-lg border border-slate-200 bg-white p-3">
                    <div className="text-xs font-semibold text-slate-500 uppercase mb-1">
                      User message
                    </div>
                    <p className="text-sm text-slate-800 whitespace-pre-wrap">
                      {selectedLog.user_message || "N/A"}
                    </p>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-white p-3">
                    <div className="text-xs font-semibold text-slate-500 uppercase mb-1">
                      Assistant reply
                    </div>
                    <p className="text-sm text-slate-800 whitespace-pre-wrap">
                      {selectedLog.assistant_message || "N/A"}
                    </p>
                  </div>
                </div>

                {selectedLog.sheet_context && (
                  <div className="rounded-lg border border-slate-200 bg-white p-3 space-y-1">
                    <div className="inline-flex items-center gap-2 text-slate-700 font-semibold text-sm">
                      <Activity className="w-4 h-4" />
                      Sheet context
                    </div>
                    <div className="text-sm text-slate-600">
                      {selectedLog.sheet_context.title || "Untitled sheet"}
                    </div>
                    {selectedLog.sheet_context.url && (
                      <a
                        href={selectedLog.sheet_context.url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs text-blue-600 hover:underline"
                      >
                        {selectedLog.sheet_context.url}
                      </a>
                    )}
                    {selectedLog.sheet_context.sheet_names && (
                      <div className="text-xs text-slate-500">
                        Tabs: {selectedLog.sheet_context.sheet_names.join(", ")}
                      </div>
                    )}
                  </div>
                )}

                {selectedLog.llm?.plan && selectedLog.llm.plan.length > 0 && (
                  <div className="rounded-lg border border-slate-200 bg-white p-3">
                    <div className="inline-flex items-center gap-2 text-slate-700 font-semibold text-sm mb-2">
                      <ClipboardList className="w-4 h-4" />
                      Internal plan
                    </div>
                    <ol className="list-decimal list-inside text-sm text-slate-700 space-y-1">
                      {selectedLog.llm.plan.map((step, index) => (
                        <li key={index}>{step}</li>
                      ))}
                    </ol>
                  </div>
                )}

                {selectedLog.execution_result && (
                  <div className="rounded-lg border border-slate-200 bg-white p-3">
                    <div className="inline-flex items-center gap-2 text-slate-700 font-semibold text-sm mb-2">
                      <Activity className="w-4 h-4" />
                      Execution result
                    </div>
                    <div className="text-xs uppercase tracking-wide text-slate-500 mb-1">
                      Status:{" "}
                      {selectedLog.execution_result.success
                        ? "Success"
                        : selectedLog.execution_result.error
                        ? "Failed"
                        : "Warning"}
                    </div>
                    {selectedLog.execution_result.output && (
                      <div className="text-sm text-slate-700 mb-1">
                        Output: {selectedLog.execution_result.output}
                      </div>
                    )}
                    {selectedLog.execution_result.notes && (
                      <div className="text-sm text-slate-700 mb-1">
                        Notes: {selectedLog.execution_result.notes}
                      </div>
                    )}
                    {selectedLog.execution_result.error && (
                      <div className="text-sm text-red-600">
                        Error: {selectedLog.execution_result.error}
                      </div>
                    )}
                    {selectedLog.execution_result.code && (
                      <details className="mt-2 text-xs text-slate-600">
                        <summary className="cursor-pointer text-blue-600">
                          View code
                        </summary>
                        <pre className="mt-2 bg-slate-900 text-slate-50 p-3 rounded-lg overflow-auto text-xs">
                          {selectedLog.execution_result.code}
                        </pre>
                      </details>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}








