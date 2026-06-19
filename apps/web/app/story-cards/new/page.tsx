"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

interface ClaimRow {
  value: string;
  unit: string;
  context: string;
}

export default function NewStoryPage() {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [storyQuestion, setStoryQuestion] = useState("");
  const [summary, setSummary] = useState("");
  const [claims, setClaims] = useState<ClaimRow[]>([{ value: "", unit: "", context: "" }]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function addClaim() {
    setClaims((prev) => [...prev, { value: "", unit: "", context: "" }]);
  }

  function removeClaim(i: number) {
    setClaims((prev) => prev.filter((_, idx) => idx !== i));
  }

  function updateClaim(i: number, field: keyof ClaimRow, val: string) {
    setClaims((prev) => prev.map((c, idx) => (idx === i ? { ...c, [field]: val } : c)));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const validClaims = claims
        .filter((c) => c.value.trim() && c.unit.trim())
        .map((c) => ({ value: parseFloat(c.value), unit: c.unit.trim(), context: c.context.trim() }));

      const card = await api.storyCards.create({
        title: title.trim(),
        story_question: storyQuestion.trim() || undefined,
        summary: summary.trim() || undefined,
        numeric_claims: validClaims,
      } as Parameters<typeof api.storyCards.create>[0]);

      router.push(`/story-cards/${card.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to create story");
      setLoading(false);
    }
  }

  return (
    <div className="max-w-2xl">
      <a href="/story-cards" className="text-sm text-slate-500 hover:text-red-600 mb-4 inline-block">
        ← All Stories
      </a>
      <h1 className="text-2xl font-bold mb-6">New Story</h1>

      <form onSubmit={handleSubmit} className="space-y-5">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">
            Title <span className="text-red-500">*</span>
          </label>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-red-500"
            placeholder="e.g. 出口連兩月下滑 電子業衝擊最重"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Story Question</label>
          <input
            type="text"
            value={storyQuestion}
            onChange={(e) => setStoryQuestion(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-red-500"
            placeholder="e.g. 近兩月出口金額各是多少？"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1">Summary</label>
          <textarea
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            rows={3}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-red-500 resize-none"
          />
        </div>

        <div>
          <div className="flex items-center justify-between mb-2">
            <label className="block text-sm font-medium text-slate-700">Numeric Claims</label>
            <button
              type="button"
              onClick={addClaim}
              className="text-xs text-red-600 hover:text-red-700 font-medium"
            >
              + Add
            </button>
          </div>
          <div className="space-y-2">
            {claims.map((c, i) => (
              <div key={i} className="flex gap-2 items-center">
                <input
                  type="number"
                  value={c.value}
                  onChange={(e) => updateClaim(i, "value", e.target.value)}
                  placeholder="Value"
                  className="w-28 px-2 py-1.5 border border-slate-300 rounded text-sm focus:outline-none focus:ring-2 focus:ring-red-500"
                />
                <input
                  type="text"
                  value={c.unit}
                  onChange={(e) => updateClaim(i, "unit", e.target.value)}
                  placeholder="Unit"
                  className="w-24 px-2 py-1.5 border border-slate-300 rounded text-sm focus:outline-none focus:ring-2 focus:ring-red-500"
                />
                <input
                  type="text"
                  value={c.context}
                  onChange={(e) => updateClaim(i, "context", e.target.value)}
                  placeholder="Context"
                  className="flex-1 px-2 py-1.5 border border-slate-300 rounded text-sm focus:outline-none focus:ring-2 focus:ring-red-500"
                />
                {claims.length > 1 && (
                  <button
                    type="button"
                    onClick={() => removeClaim(i)}
                    className="text-slate-400 hover:text-red-500 text-xs px-1"
                  >
                    ✕
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {error && <p className="text-sm text-red-600">{error}</p>}

        <div className="flex gap-3 pt-2">
          <button
            type="submit"
            disabled={loading || !title.trim()}
            className="px-5 py-2 bg-red-600 text-white text-sm font-semibold rounded-lg hover:bg-red-700 disabled:opacity-50 transition-colors"
          >
            {loading ? "Creating…" : "Create Story"}
          </button>
          <a
            href="/story-cards"
            className="px-5 py-2 bg-slate-100 text-slate-700 text-sm font-semibold rounded-lg hover:bg-slate-200 transition-colors"
          >
            Cancel
          </a>
        </div>
      </form>
    </div>
  );
}
