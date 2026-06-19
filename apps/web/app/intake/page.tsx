"use client";
import { useState } from "react";
import { api, type StoryCard } from "@/lib/api";

interface RunResult {
  created: number;
  skipped: number;
  candidates: string[];
}

export default function IntakePage() {
  const [runResult, setRunResult] = useState<RunResult | null>(null);
  const [shortlistResult, setShortlistResult] = useState<StoryCard[] | null>(null);
  const [lastRun, setLastRun] = useState<Date | null>(null);
  const [runLoading, setRunLoading] = useState(false);
  const [shortlistLoading, setShortlistLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleRun() {
    setRunLoading(true);
    setError(null);
    try {
      const result = await api.intake.run();
      setRunResult(result);
      setLastRun(new Date());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Intake failed");
    } finally {
      setRunLoading(false);
    }
  }

  async function handleShortlist() {
    setShortlistLoading(true);
    setError(null);
    try {
      const cards = await api.intake.shortlist();
      setShortlistResult(cards);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Shortlist failed");
    } finally {
      setShortlistLoading(false);
    }
  }

  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-bold mb-2">Intake</h1>
      <p className="text-sm text-slate-500 mb-6">
        Pull the latest CNA RSS feed, score items for chartability, and shortlist the top candidates.
      </p>

      <div className="bg-white border border-slate-200 rounded-xl p-5 mb-6">
        <div className="flex flex-wrap gap-3 items-center">
          <button
            onClick={handleRun}
            disabled={runLoading}
            className="px-4 py-2 bg-red-600 text-white text-sm font-semibold rounded-lg hover:bg-red-700 disabled:opacity-50 transition-colors"
          >
            {runLoading ? "Running…" : "Run Intake"}
          </button>
          <button
            onClick={handleShortlist}
            disabled={shortlistLoading}
            className="px-4 py-2 bg-slate-100 text-slate-700 text-sm font-semibold rounded-lg hover:bg-slate-200 disabled:opacity-50 transition-colors"
          >
            {shortlistLoading ? "Shortlisting…" : "Shortlist Top 5"}
          </button>
          {lastRun && (
            <span className="text-xs text-slate-400 font-mono">
              Last run: {lastRun.toLocaleTimeString("zh-TW")}
            </span>
          )}
        </div>
        {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      </div>

      {runResult && (
        <div className="bg-white border border-slate-200 rounded-xl p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-700 mb-3">Intake Result</h2>
          <div className="flex gap-6 mb-4">
            <div>
              <p className="text-2xl font-bold text-slate-900">{runResult.created}</p>
              <p className="text-xs text-slate-500">Stories created</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-slate-400">{runResult.skipped}</p>
              <p className="text-xs text-slate-500">Skipped</p>
            </div>
          </div>
          {runResult.candidates.length > 0 && (
            <div>
              <p className="text-xs font-medium text-slate-500 mb-2">Candidates</p>
              <ul className="space-y-1">
                {runResult.candidates.map((c, i) => (
                  <li key={i} className="text-sm text-slate-700 flex gap-2">
                    <span className="text-slate-400 font-mono text-xs w-4 shrink-0">{i + 1}</span>
                    {c}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {shortlistResult && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          <div className="px-4 py-3 border-b border-slate-100 bg-slate-50">
            <h2 className="text-sm font-semibold text-slate-700">
              Shortlisted — {shortlistResult.length} stories
            </h2>
          </div>
          {shortlistResult.length === 0 ? (
            <p className="px-4 py-6 text-sm text-slate-400 text-center">No stories shortlisted.</p>
          ) : (
            <ul className="divide-y divide-slate-50">
              {shortlistResult.map((c: StoryCard) => (
                <li key={c.id} className="px-4 py-3 hover:bg-slate-50">
                  <a href={`/story-cards/${c.id}`} className="block">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-medium text-slate-900 hover:text-red-600">
                        {c.title}
                      </p>
                      {c.news_relevance_score != null && (
                        <span className="text-xs font-mono text-slate-400 shrink-0">
                          {Math.round(c.news_relevance_score * 100)}%
                        </span>
                      )}
                    </div>
                    {c.story_question && (
                      <p className="mt-0.5 text-xs text-slate-500">{c.story_question}</p>
                    )}
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
