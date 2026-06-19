"use client";
import useSWR from "swr";
import { api, type StoryCard } from "@/lib/api";

const STATUS_GROUPS = [
  { label: "Awaiting Review",   statuses: ["AWAITING_EDITORIAL_REVIEW"], color: "bg-yellow-100 text-yellow-800" },
  { label: "In Production",     statuses: ["APPROVED_FOR_PRODUCTION", "DATA_COLLECTION_IN_PROGRESS", "DATA_READY"], color: "bg-blue-100 text-blue-800" },
  { label: "Awaiting Publish",  statuses: ["CHART_DRAFT_READY", "AWAITING_PUBLISH_APPROVAL"], color: "bg-purple-100 text-purple-800" },
  { label: "Published",         statuses: ["PUBLISHED"], color: "bg-green-100 text-green-800" },
  { label: "Needs Attention",   statuses: ["DATA_QA_FAILED", "CORRECTION_PENDING", "STALE"], color: "bg-red-100 text-red-800" },
];

function StatusBadge({ status }: { status: string }) {
  const group = STATUS_GROUPS.find(g => g.statuses.includes(status));
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${group?.color ?? "bg-slate-100 text-slate-700"}`}>
      {status.replace(/_/g, " ")}
    </span>
  );
}

export default function Dashboard() {
  const { data: cards, isLoading } = useSWR("story-cards", () => api.storyCards.list(), { refreshInterval: 10000 });

  const grouped = STATUS_GROUPS.map(g => ({
    ...g,
    cards: (cards ?? []).filter((c: StoryCard) => g.statuses.includes(c.status)),
  }));

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Dashboard</h1>
      {isLoading && <p className="text-slate-500">Loading…</p>}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {grouped.map(group => (
          <section key={group.label} className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-100 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-700">{group.label}</h2>
              <span className="text-xs font-mono text-slate-400">{group.cards.length}</span>
            </div>
            {group.cards.length === 0
              ? <p className="px-4 py-6 text-sm text-slate-400 text-center">No stories</p>
              : <ul className="divide-y divide-slate-50">
                  {group.cards.map((c: StoryCard) => (
                    <li key={c.id} className="px-4 py-3 hover:bg-slate-50 transition-colors">
                      <a href={`/story-cards/${c.id}`} className="block">
                        <div className="flex items-start justify-between gap-2">
                          <p className="text-sm font-medium text-slate-900 line-clamp-2">{c.title}</p>
                          <StatusBadge status={c.status} />
                        </div>
                        {c.story_question && (
                          <p className="mt-1 text-xs text-slate-500 line-clamp-1">{c.story_question}</p>
                        )}
                      </a>
                    </li>
                  ))}
                </ul>
            }
          </section>
        ))}
      </div>
    </div>
  );
}
