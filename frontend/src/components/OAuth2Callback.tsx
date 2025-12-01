import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { CheckCircle, XCircle, Loader2 } from "lucide-react";

export default function OAuth2Callback() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [message, setMessage] = useState("");

  useEffect(() => {
    const success = searchParams.get("success");
    const error = searchParams.get("error");
    const email = searchParams.get("email");

    if (success === "true") {
      setStatus("success");
      setMessage(
        email
          ? `Successfully connected Google account: ${email}`
          : "Successfully connected your Google account!"
      );
      // Redirect to home after 2 seconds
      setTimeout(() => {
        navigate("/");
      }, 2000);
    } else if (error) {
      setStatus("error");
      setMessage(
        error === "invalid_state"
          ? "Invalid authorization state. Please try again."
          : `Connection failed: ${decodeURIComponent(error)}`
      );
      // Redirect to home after 3 seconds
      setTimeout(() => {
        navigate("/");
      }, 3000);
    } else {
      setStatus("loading");
      setMessage("Processing authorization...");
    }
  }, [searchParams, navigate]);

  return (
    <div className="min-h-screen bg-linear-to-br from-slate-50 via-blue-50 to-indigo-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl sm:rounded-2xl shadow-2xl border border-slate-200 p-6 sm:p-8 md:p-12 max-w-md w-full text-center">
        {status === "loading" && (
          <>
            <Loader2 className="w-12 h-12 sm:w-16 sm:h-16 text-blue-600 animate-spin mx-auto mb-4" />
            <h2 className="text-xl sm:text-2xl font-bold text-slate-800 mb-2">
              Connecting...
            </h2>
            <p className="text-slate-600">{message}</p>
          </>
        )}

        {status === "success" && (
          <>
            <CheckCircle className="w-12 h-12 sm:w-16 sm:h-16 text-green-600 mx-auto mb-4" />
            <h2 className="text-xl sm:text-2xl font-bold text-slate-800 mb-2">
              Connected!
            </h2>
            <p className="text-slate-600 mb-4">{message}</p>
            <p className="text-sm text-slate-500">
              Redirecting to home page...
            </p>
          </>
        )}

        {status === "error" && (
          <>
            <XCircle className="w-12 h-12 sm:w-16 sm:h-16 text-red-600 mx-auto mb-4" />
            <h2 className="text-xl sm:text-2xl font-bold text-slate-800 mb-2">
              Connection Failed
            </h2>
            <p className="text-slate-600 mb-4">{message}</p>
            <p className="text-sm text-slate-500">
              Redirecting to home page...
            </p>
          </>
        )}
      </div>
    </div>
  );
}





