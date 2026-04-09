import { useEffect, useRef, useState } from "react";
import { Send, Loader2, ImagePlus, X } from "lucide-react";
import ReactMarkdown from "react-markdown";

export default function ChatPanel({
  messages,
  preview,
  loading,
  onSend,
  onSendWithImage,
  disabled,
}) {
  const [input, setInput] = useState("");
  const [attachment, setAttachment] = useState(null);
  const [attachPreview, setAttachPreview] = useState(null);
  const fileRef = useRef(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  function attachFile(f) {
    if (!f || !f.type.startsWith("image/")) return;
    setAttachment(f);
    setAttachPreview(URL.createObjectURL(f));
  }

  function removeAttachment() {
    setAttachment(null);
    setAttachPreview(null);
    if (fileRef.current) fileRef.current.value = "";
  }

  function handleSubmit(e) {
    e.preventDefault();
    if ((!input.trim() && !attachment) || disabled) return;

    if (attachment && onSendWithImage) {
      onSendWithImage(input.trim(), attachment);
    } else {
      onSend(input.trim());
    }

    setInput("");
    removeAttachment();
  }

  return (
    <div className="flex flex-col flex-1 gap-4">
      {preview && (
        <div className="flex justify-center">
          <img
            src={preview}
            alt="Uploaded food"
            className="h-32 w-32 object-cover rounded-xl border border-emerald-200 shadow-sm"
          />
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-4 min-h-[300px] max-h-[60vh] pr-1">
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[85%] px-4 py-3 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap
                ${
                  msg.role === "user"
                    ? "bg-emerald-600 text-white rounded-br-sm"
                    : "bg-white text-gray-800 border border-green-200 rounded-bl-sm shadow-sm"
                }`}
            >
              {msg.role === "assistant" ? (
                <div className="prose prose-sm prose-emerald max-w-none">
                  <ReactMarkdown>{msg.content}</ReactMarkdown>
                </div>
              ) : (
                msg.content
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="bg-white border border-green-200 px-4 py-3 rounded-2xl rounded-bl-sm shadow-sm flex items-center gap-2 text-emerald-600 text-sm">
              <Loader2 size={16} className="animate-spin" />
              Analyzing…
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <form onSubmit={handleSubmit} className="space-y-0">
        {/* Attachment preview */}
        {attachPreview && (
          <div className="flex items-center gap-2 bg-white border border-green-200 border-b-0 rounded-t-xl px-3 py-2">
            <img
              src={attachPreview}
              alt="Attached"
              className="h-12 w-12 object-cover rounded-lg border border-emerald-200"
            />
            <span className="text-xs text-gray-500 truncate flex-1">
              {attachment?.name}
            </span>
            <button
              type="button"
              onClick={removeAttachment}
              className="text-gray-400 hover:text-red-500 transition-colors cursor-pointer"
            >
              <X size={14} />
            </button>
          </div>
        )}

        <div
          className={`flex items-center gap-2 bg-white border border-green-200 px-3 py-2 shadow-sm ${
            attachPreview ? "rounded-b-xl" : "rounded-xl"
          }`}
        >
          {/* Upload button */}
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            disabled={disabled}
            className="text-emerald-500 hover:text-emerald-700 disabled:opacity-40 transition-colors cursor-pointer"
            title="Attach food photo"
          >
            <ImagePlus size={20} />
          </button>

          <input
            ref={fileRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={(e) => attachFile(e.target.files?.[0])}
          />

          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about this food…"
            className="flex-1 bg-transparent outline-none text-sm text-gray-700 placeholder:text-gray-400"
            disabled={disabled}
          />

          <button
            type="submit"
            disabled={disabled || (!input.trim() && !attachment)}
            className="text-emerald-600 hover:text-emerald-800 disabled:opacity-40 transition-colors cursor-pointer"
          >
            <Send size={18} />
          </button>
        </div>
      </form>
    </div>
  );
}
