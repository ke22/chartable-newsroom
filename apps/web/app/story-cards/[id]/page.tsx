"use client";
import { useState } from "react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { api, type AuditEvent, type StoryCard } from "@/lib/api";

interface NumericClaim {
  value: number;
  unit: string;
  context: string;
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    AWAITING_EDITORIAL_REVIEW: "bg-yellow-100 text-yellow-800",
    APPROVED_FOR_PRODUCTION: "bg-blue-100 text-blue-800",
    DATA_COLLECTION_IN_PROGRESS: "bg-blue-100 text-blue-800",
    DATA_READY: "bg-blue-100 text-blue-800",
    CHART_DRAFT_READY: "bg-purple-100 text-purple-800",
    AWAITING_PUBLISH_APPROVAL: "bg-purple-100 text-purple-800",
    PUBLISHED: "bg-green-100 text-green-800",
    REJECTED: "bg-red-100 text-red-800",
    DATA_QA_FAILED: "bg-red-100 text-red-800",
    STALE: "bg-orange-100 text-orange-800",
  };
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded text-xs font-semibold ${colors[status] ?? "bg-slate-100 text-slate-700"}`}>
      {status.replace(/_/g, " ")}
    </span>
  );
}

function Actions({ card, onMutate }: { card: StoryCard; onMutate: () => void }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function act(fn: () => Promise<unknown>) {
    setLoading(true);
    setError(null);
    try {
      await fn();
      onMutate();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Action failed");
    } finally {
      setLoading(false);
    }
  }

  function handleReject() {
    const reason = prompt("Rejection reason:");
    if (!reason) return;
    act(() => api.storyCards.reject(card.id, reason));
  }

  if (card.status === "AWAITING_EDITORIAL_REVIEW") {
    return (
      <div className="flex gap-3">
        <button
          disabled={loading}
          onClick={() => act(() => api.storyCards.approve(card.id))}
          className="px-4 py-2 bg-red-600 text-white text-sm font-semibold rounded-lg hover:bg-red-700 disabled:opacity-50 transition-colors"
        >
          Approve
        </button>
        <button
          disabled={loading}
          onClick={handleReject}
          className="px-4 py-2 bg-slate-100 text-slate-700 text-sm font-semibold rounded-lg hover:bg-slate-200 disabled:opacity-50 transition-colors"
        >
          Reject
        </button>
        {error && <p className="text-sm text-red-600 self-center">{error}</p>}
      </div>
    );
  }

  if (card.status === "SHORTLISTED") {
    return (
      <div className="flex gap-3">
        <button
          disabled={loading}
          onClick={() => act(() => api.storyCards.sendForReview(card.id))}
          className="px-4 py-2 bg-red-600 text-white text-sm font-semibold rounded-lg hover:bg-red-700 disabled:opacity-50 transition-colors"
        >
          Send for Review
        </button>
        {error && <p className="text-sm text-red-600 self-center">{error}</p>}
      </div>
    );
  }

  return null;
}

export default function StoryCardDetail() {
  const { id } = useParams<{ id: string }>();
  const { data: card, isLoading, mutate } = useSWR(
    id ? `story-card-${id}` : null,
    () => api.storyCards.get(id)
  );
  const { data: events } = useSWR(
    id ? `audit-${id}` : null,
    () => api.audit.provenance("story_card", id)
  );

  if (isLoading) return <p className="text-slate-500">Loading…</p>;
  if (!card) return <p className="text-red-600">Story not found.</p>;

  const claims = (card.numeric_claims ?? []) as NumericClaim[];

  return (
    <div className="max-w-3xl">
      <a href="/story-cards" className="text-sm text-slate-500 hover:text-red-600 mb-4 inline-block">
        ← All Stories
      </a>

      <div className="flex items-start justify-between gap-4 mb-6">
        <h1 className="text-2xl font-bold leading-snug">{card.title}</h1>
        <StatusBadge status={card.status} />
      </div>

      <Actions card={card} onMutate={() => mutate()} />

      <div className="mt-6 bg-white border border-slate-200 rounded-xl divide-y divide-slate-100">
        {card.story_question && (
          <div className="px-4 py-3">
            <p className="text-xs font-medium text-slate-500 mb-1">Story Question</p>
            <p className="text-sm text-slate-900">{card.story_question}</p>
          </div>
        )}
        {card.summary && (
          <div className="px-4 py-3">
            <p className="text-xs font-medium text-slate-500 mb-1">Summary</p>
            <p className="text-sm text-slate-700">{card.summary}</p>
          </div>
        )}
        <div className="px-4 py-3 flex gap-8 text-sm">
          <div>
            <p className="text-xs font-medium text-slate-500 mb-1">Discovered</p>
            <p className="font-mono text-xs text-slate-700">
              {new Date(card.discovered_at).toLocaleString("zh-TW")}
            </p>
          </div>
          {card.news_relevance_score != null && (
            <div>
              <p className="text-xs font-medium text-slate-500 mb-1">Relevance</p>
              <p className="text-sm text-slate-700">
                {Math.round(card.news_relevance_score * 100)}%
              </p>
            </div>
          )}
        </div>
      </div>

      {claims.length > 0 && (
        <div className="mt-6">
          <h2 className="text-sm font-semibold text-slate-700 mb-2">Numeric Claims</h2>
          <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-100">
                <tr>
                  <th className="text-left px-4 py-2 font-medium text-slate-600">Value</th>
                  <th className="text-left px-4 py-2 font-medium text-slate-600">Unit</th>
                  <th className="text-left px-4 py-2 font-medium text-slate-600">Context</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {claims.map((c, i) => (
                  <tr key={i}>
                    <td className="px-4 py-2 font-mono text-slate-900">{c.value}</td>
                    <td className="px-4 py-2 text-slate-600">{c.unit}</td>
                    <td className="px-4 py-2 text-slate-500">{c.context}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {(card.status === "CHART_DRAFT_READY" || card.status === "AWAITING_PUBLISH_APPROVAL") && (
        <div className="mt-6">
          <h2 className="text-sm font-semibold text-slate-700 mb-2">Chart Preview</h2>
          <div className="bg-white border border-slate-200 rounded-xl p-4">
            <p className="text-xs text-slate-400 mb-2">
              Chart spec preview — approve or request revision via API
            </p>
            <img
              src={api.chartSpecs.previewUrl(id)}
              alt="Chart preview"
              className="max-w-full"
              onError={(e) => {
                (e.target as HTMLImageElement).style.display = "none";
              }}
            />
          </div>
        </div>
      )}

      <div className="mt-8">
        <h2 className="text-sm font-semibold text-slate-700 mb-3">Audit Trail</h2>
        {!events || events.length === 0 ? (
          <p className="text-sm text-slate-400">No audit events.</p>
        ) : (
          <ol className="relative border-l border-slate-200 ml-2">
            {events.map((e: AuditEvent) => (
              <li key={e.id} className="mb-4 ml-4">
                <div className="absolute -left-1.5 w-3 h-3 rounded-full bg-slate-300 border-2 border-white" />
                <p className="text-xs font-semibold text-slate-800">
                  {e.event_type.replace(/_/g, " ")}
                </p>
                <p className="text-xs text-slate-500">
                  {e.actor_id ?? e.actor_type} · {new Date(e.created_at).toLocaleString("zh-TW")}
                </p>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
