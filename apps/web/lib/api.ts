const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  storyCards: {
    list: (status?: string) =>
      apiFetch<StoryCard[]>(`/api/v1/story-cards${status ? `?status=${status}` : ""}`),
    get: (id: string) => apiFetch<StoryCard>(`/api/v1/story-cards/${id}`),
    create: (body: Partial<StoryCard>) =>
      apiFetch<StoryCard>("/api/v1/story-cards", { method: "POST", body: JSON.stringify(body) }),
    approve: (id: string, reviewer_id = "editor") =>
      apiFetch<StoryCard>(`/api/v1/story-cards/${id}/approve`, {
        method: "POST",
        body: JSON.stringify({ reviewer_id }),
      }),
    reject: (id: string, reason: string, reviewer_id = "editor") =>
      apiFetch<StoryCard>(`/api/v1/story-cards/${id}/reject`, {
        method: "POST",
        body: JSON.stringify({ reason, reviewer_id }),
      }),
    sendForReview: (id: string) =>
      apiFetch<StoryCard>(`/api/v1/story-cards/${id}/send-for-review`, {
        method: "POST",
        body: "{}",
      }),
  },
  intake: {
    run: () =>
      apiFetch<{ created: number; skipped: number; candidates: string[] }>("/api/v1/intake/run", {
        method: "POST",
      }),
    shortlist: () =>
      apiFetch<StoryCard[]>("/api/v1/intake/shortlist", { method: "POST" }),
  },
  chartSpecs: {
    previewUrl: (id: string) => `${API_BASE}/api/v1/chart-specs/${id}/preview`,
    approve: (id: string, reviewer_id = "editor") =>
      apiFetch(`/api/v1/chart-specs/${id}/approve?reviewer_id=${reviewer_id}`, { method: "POST" }),
  },
  audit: {
    provenance: (entityType: string, entityId: string) =>
      apiFetch<AuditEvent[]>(`/api/v1/entities/${entityType}/${entityId}/provenance`),
  },
};

// ── Types (mirrors Pydantic schemas) ──────────────────────────────────────────

export interface StoryCard {
  id: string;
  title: string;
  summary: string | null;
  event_date: string | null;
  discovered_at: string;
  story_question: string | null;
  news_relevance_score: number | null;
  status: string;
  numeric_claims: unknown[];
  entities: unknown[];
}

export interface AuditEvent {
  id: string;
  entity_type: string;
  entity_id: string;
  event_type: string;
  actor_type: string;
  actor_id: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
}
