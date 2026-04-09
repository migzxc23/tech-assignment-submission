import { useCallback, useRef, useState } from "react";
import { Send, ImagePlus, X } from "lucide-react";

export default function QueryInput({ onSubmit }) {
  const fileRef = useRef(null);
  const [text, setText] = useState("");
  const [file, setFile] = useState(null);
  const [filePreview, setFilePreview] = useState(null);

  function attachFile(f) {
    if (!f || !f.type.startsWith("image/")) return;
    setFile(f);
    setFilePreview(URL.createObjectURL(f));
  }

  function removeFile() {
    setFile(null);
    setFilePreview(null);
    if (fileRef.current) fileRef.current.value = "";
  }

  function handleSubmit(e) {
    e.preventDefault();
    if (!text.trim() && !file) return;
    onSubmit(text.trim(), file);
  }

  const handleDrop = useCallback((e) => {
    e.preventDefault();
    attachFile(e.dataTransfer?.files?.[0]);
  }, []);

  return (
    <div className="flex flex-col items-center gap-8 mt-10">
      <div className="text-center space-y-2">
        <h2 className="text-3xl font-semibold text-emerald-800">
          What would you like to know?
        </h2>
        <p className="text-emerald-600 text-sm max-w-lg">
          Ask any question about food, nutrition, dietary advice, or cooking.
          Optionally attach a food photo for an FDA-compliant nutrition label.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        onDragOver={(e) => e.preventDefault()}
        onDrop={handleDrop}
        className="w-full max-w-2xl space-y-3"
      >
        {/* Text area */}
        <div className="bg-white border border-green-200 rounded-2xl shadow-sm focus-within:ring-2 focus-within:ring-emerald-400 transition-shadow">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="e.g. &quot;What are the health benefits of avocados?&quot;"
            rows={3}
            className="w-full bg-transparent resize-none outline-none text-sm text-gray-700 placeholder:text-gray-400 px-4 pt-4 pb-2"
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSubmit(e);
              }
            }}
          />

          {/* Attached image preview */}
          {filePreview && (
            <div className="px-4 pb-2 flex items-center gap-2">
              <img
                src={filePreview}
                alt="Attached"
                className="h-16 w-16 object-cover rounded-lg border border-emerald-200"
              />
              <button
                type="button"
                onClick={removeFile}
                className="text-gray-400 hover:text-red-500 transition-colors cursor-pointer"
              >
                <X size={16} />
              </button>
            </div>
          )}

          {/* Action bar */}
          <div className="flex items-center justify-between px-4 pb-3">
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className="flex items-center gap-1.5 text-sm text-emerald-600 hover:text-emerald-800 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 px-3 py-1.5 rounded-lg transition-colors cursor-pointer"
            >
              <ImagePlus size={18} />
              {file ? "Change image" : "Attach food photo"}
            </button>

            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => attachFile(e.target.files?.[0])}
            />

            <button
              type="submit"
              disabled={!text.trim() && !file}
              className="bg-emerald-600 hover:bg-emerald-700 disabled:opacity-40 text-white text-sm font-medium px-4 py-1.5 rounded-lg transition-colors flex items-center gap-1.5 cursor-pointer"
            >
              <Send size={14} />
              Ask
            </button>
          </div>
        </div>

        {/* Quick suggestions */}
        <div className="flex flex-wrap gap-2 justify-center">
          {[
            "How many calories in a banana?",
            "Is oatmeal good for cholesterol?",
            "Best protein sources for vegetarians",
          ].map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => setText(q)}
              className="text-xs bg-white/70 border border-emerald-200 text-emerald-700 px-3 py-1.5 rounded-full hover:bg-emerald-50 transition-colors cursor-pointer"
            >
              {q}
            </button>
          ))}
        </div>
      </form>
    </div>
  );
}
