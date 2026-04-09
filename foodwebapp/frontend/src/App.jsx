import { useState } from "react";
import QueryInput from "./components/QueryInput";
import ChatPanel from "./components/ChatPanel";
import { ask, analyzeFood, chat } from "./api";

export default function App() {
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  async function handleInitialSubmit(text, file) {
    setError(null);
    setLoading(true);
    setMessages([]);
    setSessionId(null);
    setPreview(file ? URL.createObjectURL(file) : null);

    const userMsg = { role: "user", content: text || (file ? "Analyze this food image" : "") };
    setMessages([userMsg]);

    try {
      let data;
      if (file) {
        data = await analyzeFood(file, text);
      } else {
        data = await ask(text);
      }
      setSessionId(data.session_id);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.response },
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSend(text) {
    if (!sessionId || !text.trim()) return;

    const userMsg = { role: "user", content: text };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);
    setError(null);

    try {
      const data = await chat(sessionId, text);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.response },
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSendWithImage(text, file) {
    if (!file && !text.trim()) return;

    const userMsg = { role: "user", content: text || "Analyze this food image" };
    setMessages((prev) => [...prev, userMsg]);
    setPreview(URL.createObjectURL(file));
    setLoading(true);
    setError(null);

    try {
      const data = await analyzeFood(file, text);
      setSessionId(data.session_id);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.response },
      ]);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleReset() {
    setSessionId(null);
    setMessages([]);
    setPreview(null);
    setError(null);
    setLoading(false);
  }

  const inSession = sessionId || loading;

  return (
    <div className="min-h-screen bg-gradient-to-br from-green-50 to-emerald-100 flex flex-col">
      <header className="bg-white/80 backdrop-blur border-b border-green-200 sticky top-0 z-10">
        <div className="max-w-4xl mx-auto flex items-center justify-between px-4 py-3">
          <h1
            className="text-xl font-bold text-emerald-700 tracking-tight flex items-center gap-2 cursor-pointer"
            onClick={handleReset}
          >
            <span className="text-2xl">🥗</span> NutriLens
          </h1>
          {inSession && (
            <button
              onClick={handleReset}
              className="text-sm text-emerald-600 hover:text-emerald-800 font-medium cursor-pointer"
            >
              + New Conversation
            </button>
          )}
        </div>
      </header>

      <main className="flex-1 max-w-4xl w-full mx-auto px-4 py-6 flex flex-col gap-6">
        {error && (
          <div className="bg-red-50 border border-red-300 text-red-700 px-4 py-3 rounded-lg text-sm">
            {error}
          </div>
        )}

        {!inSession ? (
          <QueryInput onSubmit={handleInitialSubmit} />
        ) : (
          <ChatPanel
            messages={messages}
            preview={preview}
            loading={loading}
            onSend={handleSend}
            onSendWithImage={handleSendWithImage}
            disabled={loading || !sessionId}
          />
        )}
      </main>

      <footer className="text-center text-xs text-emerald-600/60 py-3">
        Powered by Google Gemini &middot; For informational purposes only
      </footer>
    </div>
  );
}
