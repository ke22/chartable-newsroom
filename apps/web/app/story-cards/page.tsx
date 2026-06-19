"use client";
import useSWR from "swr";
import { api, type StoryCard } from "@/lib/api";

export default function StoryCardsPage() {
  const { data: cards, isLoading, mutate } = useSWR("all-story-cards", () => api.storyCards.list());

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">All Stories</h1>
        <a href="/story-cards/new" className="px-4 py-2 bg-red-600 text-white text-sm font-semibold rounded-lg hover:bg-red-700 transition-colors">
          + New Story
        </a>
      </div>
      {isLoading && <p className="text-slate-500">Loading…</p>}
      <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <table className="w-full text-sm">
          <thead className="border-b border-slate-100 bg-slate-50">
            <tr>
              <th className="text-left px-4 py-3 font-medium text-slate-600">Title</th>
              <th className="text-left px-4 py-3 font-medium text-slate-600">Story Question</th>
              <th className="text-left px-4 py-3 font-medium text-slate-600">Status</th>
              <th className="text-left px-4 py-3 font-medium text-slate-600">Discovered</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-50">
            {(cards ?? []).map((c: StoryCard) => (
              <tr key={c.id} className="hover:bg-slate-50">
                <td className="px-4 py-3">
                  <a href={`/story-cards/${c.id}`} className="font-medium text-slate-900 hover:text-red-600">{c.title}</a>
                </td>
                <td className="px-4 py-3 text-slate-500 max-w-xs truncate">{c.story_question ?? "—"}</td>
                <td className="px-4 py-3">
                  <span className="px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-700">
                    {c.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-slate-400 text-xs font-mono">
                  {new Date(c.discovered_at).toLocaleDateString("zh-TW")}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
