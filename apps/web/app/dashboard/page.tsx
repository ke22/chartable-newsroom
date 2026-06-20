"use client";
import useSWR, { mutate as swrMutate } from "swr";
import { useState } from "react";
import { api, type StoryCard, type Observation } from "@/lib/api";

// ── Data status helpers ───────────────────────────────────────────────────────

function DataStatusDot({ status }: { status: string | null }) {
  if (!status) return null;
  const color =
    status === "DATA_VALIDATED" ? "bg-emerald-400" :
    status === "DATA_PARTIAL"   ? "bg-amber-400" :
    status === "DATA_SEARCHING" ? "bg-slate-300" :
    status === "DATA_UNUSABLE"  ? "bg-red-400" : null;
  if (!color) return null;
  return (
    <span
      title={status}
      className={`inline-block w-2 h-2 rounded-full shrink-0 mt-1 ${color}`}
    />
  );
}

// ── Pipeline stage definitions ────────────────────────────────────────────────

const STAGES = [
  {
    key: "queue",
    label: "Queue",
    statuses: ["DISCOVERED", "ENRICHED", "QUALIFICATION_PENDING", "QUALIFIED"],
    accent: { card: "bg-white border-slate-200", num: "text-slate-800", badge: "bg-slate-100 text-slate-600" },
  },
  {
    key: "shortlisted",
    label: "Shortlisted",
    statuses: ["SHORTLISTED"],
    accent: { card: "bg-blue-50 border-blue-200", num: "text-blue-700", badge: "bg-blue-100 text-blue-700" },
  },
  {
    key: "review",
    label: "In Review",
    statuses: ["AWAITING_EDITORIAL_REVIEW"],
    accent: { card: "bg-amber-50 border-amber-200", num: "text-amber-700", badge: "bg-amber-100 text-amber-700" },
  },
  {
    key: "production",
    label: "Production",
    statuses: ["APPROVED_FOR_PRODUCTION", "DATA_COLLECTION_IN_PROGRESS", "DATA_READY", "CHART_DRAFT_READY", "AWAITING_PUBLISH_APPROVAL"],
    accent: { card: "bg-violet-50 border-violet-200", num: "text-violet-700", badge: "bg-violet-100 text-violet-700" },
  },
  {
    key: "published",
    label: "Published",
    statuses: ["PUBLISHED"],
    accent: { card: "bg-emerald-50 border-emerald-200", num: "text-emerald-700", badge: "bg-emerald-100 text-emerald-700" },
  },
  {
    key: "attention",
    label: "Attention",
    statuses: ["DATA_QA_FAILED", "CORRECTION_PENDING", "STALE"],
    accent: { card: "bg-red-50 border-red-200", num: "text-red-700", badge: "bg-red-100 text-red-700" },
  },
] as const;

type StageKey = (typeof STAGES)[number]["key"];

// ── Helpers ───────────────────────────────────────────────────────────────────

function stageFor(status: string) {
  return STAGES.find(s => (s.statuses as readonly string[]).includes(status));
}

function scoreColor(score: number | null): string {
  if (score == null) return "text-slate-300";
  if (score >= 0.75) return "text-emerald-600";
  if (score >= 0.45) return "text-amber-500";
  return "text-red-500";
}

function relTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const h = Math.floor(diff / 3600000);
  if (h < 1) return `${Math.floor(diff / 60000)}m ago`;
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}

function topMetric(claims: Observation[]): string | null {
  const first = claims[0];
  if (!first) return null;
  const m = first.metric ?? first.context ?? null;
  return m ? String(m).slice(0, 52) : null;
}

// ── Sub-components ────────────────────────────────────────────────────────────

function FunnelCard({ stageKey, count, loading }: { stageKey: StageKey; count: number; loading: boolean }) {
  const stage = STAGES.find(s => s.key === stageKey)!;
  return (
    <div className={`border rounded-xl px-4 py-3 ${stage.accent.card}`}>
      <p className={`text-2xl font-bold tabular-nums ${stage.accent.num}`}>
        {loading ? <span className="opacity-30">—</span> : count}
      </p>
      <p className="text-xs text-slate-500 mt-0.5">{stage.label}</p>
    </div>
  );
}

function StoryRow({ card }: { card: StoryCard }) {
  const metric = topMetric(card.numeric_claims);
  const stage = stageFor(card.status);
  return (
    <li>
      <a
        href={`/story-cards/${card.id}`}
        className="flex items-start gap-3 px-4 py-3 hover:bg-slate-50 transition-colors"
      >
        {/* Score + data status dot */}
        <div className="shrink-0 flex items-start gap-1 pt-px">
          <span className={`text-sm font-mono font-bold w-9 text-right ${scoreColor(card.news_relevance_score)}`}>
            {card.news_relevance_score != null ? Math.round(card.news_relevance_score * 100) : "·"}
          </span>
          <DataStatusDot status={card.data_status} />
        </div>

        {/* Content */}
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-slate-900 line-clamp-1 leading-snug">{card.title}</p>
          <p className="text-xs text-slate-400 mt-0.5 line-clamp-1">
            {card.story_question ?? metric ?? " "}
          </p>
        </div>

        {/* Meta */}
        <div className="shrink-0 flex flex-col items-end gap-1">
          {stage && (
            <span className={`text-xs font-medium px-1.5 py-0.5 rounded-full ${stage.accent.badge}`}>
              {card.status.replace(/_/g, " ")}
            </span>
          )}
          <span className="text-xs text-slate-300 font-mono">{relTime(card.discovered_at)}</span>
        </div>
      </a>
    </li>
  );
}

function StorySection({
  title, badge, badgeClass, cards, empty, limit = 8,
}: {
  title: string;
  badge: number;
  badgeClass: string;
  cards: StoryCard[];
  empty: string;
  limit?: number;
}) {
  const [showAll, setShowAll] = useState(false);
  const visible = showAll ? cards : cards.slice(0, limit);
  return (
    <section className="bg-white border border-slate-200 rounded-xl overflow-hidden">
      <div className="px-4 py-2.5 border-b border-slate-100 flex items-center gap-2">
        <h2 className="text-sm font-semibold text-slate-700 flex-1">{title}</h2>
        <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${badgeClass}`}>{badge}</span>
      </div>
      {visible.length === 0 ? (
        <p className="px-4 py-5 text-sm text-slate-400 text-center">{empty}</p>
      ) : (
        <ul className="divide-y divide-slate-50">
          {visible.map(c => <StoryRow key={c.id} card={c} />)}
        </ul>
      )}
      {cards.length > limit && !showAll && (
        <button
          onClick={() => setShowAll(true)}
          className="w-full py-2 text-xs text-slate-400 hover:text-slate-600 border-t border-slate-50 transition-colors"
        >
          +{cards.length - limit} more
        </button>
      )}
    </section>
  );
}

// ── Main Dashboard ────────────────────────────────────────────────────────────

export default function Dashboard() {
  const [runLoading, setRunLoading] = useState(false);
  const [shortlistLoading, setShortlistLoading] = useState(false);
  const [monitorLoading, setMonitorLoading] = useState(false);
  const [flash, setFlash] = useState<{ msg: string; ok: boolean } | null>(null);

  const { data: allCards, isLoading } = useSWR(
    "dashboard-cards",
    () => api.storyCards.list(),
    { refreshInterval: 15_000 },
  );
  const cards: StoryCard[] = allCards ?? [];

  const byStage = Object.fromEntries(
    STAGES.map(s => [s.key, cards.filter(c => (s.statuses as readonly string[]).includes(c.status))]),
  ) as Record<StageKey, StoryCard[]>;

  async function handleRun() {
    setRunLoading(true);
    setFlash(null);
    try {
      const r = await api.intake.run();
      setFlash({ msg: `Intake done — ${r.created} new, ${r.skipped} skipped`, ok: true });
      swrMutate("dashboard-cards");
    } catch (e) {
      setFlash({ msg: e instanceof Error ? e.message : "Intake failed", ok: false });
    } finally {
      setRunLoading(false);
    }
  }

  async function handleShortlist() {
    setShortlistLoading(true);
    setFlash(null);
    try {
      const r = await api.intake.shortlist();
      setFlash({ msg: `Shortlisted ${r.length} ${r.length === 1 ? "story" : "stories"}`, ok: true });
      swrMutate("dashboard-cards");
    } catch (e) {
      setFlash({ msg: e instanceof Error ? e.message : "Shortlist failed", ok: false });
    } finally {
      setShortlistLoading(false);
    }
  }

  async function handleMonitor() {
    setMonitorLoading(true);
    setFlash(null);
    try {
      const r = await api.portalMonitor.run();
      setFlash({ msg: `Monitor done — checked ${r.checked}, ${r.new_signals} new signals, ${r.errors} errors`, ok: true });
      swrMutate("dashboard-cards");
    } catch (e) {
      setFlash({ msg: e instanceof Error ? e.message : "Portal monitor failed", ok: false });
    } finally {
      setMonitorLoading(false);
    }
  }

  const busy = runLoading || shortlistLoading || monitorLoading;

  return (
    <div className="space-y-5">
      {/* ── Header row ── */}
      <div className="flex items-center gap-3">
        <h1 className="text-2xl font-bold text-slate-900 flex-1">Dashboard</h1>
        {flash && (
          <span className={`text-xs font-mono ${flash.ok ? "text-emerald-600" : "text-red-500"}`}>
            {flash.msg}
          </span>
        )}
        <button
          onClick={handleMonitor}
          disabled={busy}
          className="px-3 py-1.5 bg-white border border-slate-200 text-slate-700 text-sm font-medium rounded-lg hover:bg-slate-50 disabled:opacity-40 transition-colors"
        >
          {monitorLoading ? "…" : "Run Portal Monitor"}
        </button>
        <button
          onClick={handleShortlist}
          disabled={busy}
          className="px-3 py-1.5 bg-white border border-slate-200 text-slate-700 text-sm font-medium rounded-lg hover:bg-slate-50 disabled:opacity-40 transition-colors"
        >
          {shortlistLoading ? "…" : "Shortlist Top 5"}
        </button>
        <button
          onClick={handleRun}
          disabled={busy}
          className="px-3 py-1.5 bg-red-600 text-white text-sm font-semibold rounded-lg hover:bg-red-700 disabled:opacity-40 transition-colors"
        >
          {runLoading ? "Running…" : "Run Intake"}
        </button>
      </div>

      {/* ── Pipeline funnel ── */}
      <div className="grid grid-cols-3 gap-3 sm:grid-cols-6">
        {STAGES.map(s => (
          <FunnelCard key={s.key} stageKey={s.key} count={byStage[s.key].length} loading={isLoading} />
        ))}
      </div>

      {/* ── Priority queues ── */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Left 2/3 */}
        <div className="lg:col-span-2 space-y-5">
          <StorySection
            title="Awaiting Editorial Review"
            badge={byStage.review.length}
            badgeClass="bg-amber-100 text-amber-700"
            cards={byStage.review}
            empty="No stories awaiting review"
          />
          <StorySection
            title="Shortlisted"
            badge={byStage.shortlisted.length}
            badgeClass="bg-blue-100 text-blue-700"
            cards={byStage.shortlisted}
            empty="No shortlisted stories — run Shortlist Top 5 to promote the best candidates"
          />
          {byStage.production.length > 0 && (
            <StorySection
              title="In Production"
              badge={byStage.production.length}
              badgeClass="bg-violet-100 text-violet-700"
              cards={byStage.production}
              empty=""
            />
          )}
          <StorySection
            title="Intake Queue"
            badge={byStage.queue.length}
            badgeClass="bg-slate-100 text-slate-600"
            cards={byStage.queue}
            empty="Queue is empty — run intake to fetch new candidates"
            limit={5}
          />
        </div>

        {/* Right 1/3 */}
        <div className="space-y-5">
          {byStage.attention.length > 0 && (
            <StorySection
              title="Needs Attention"
              badge={byStage.attention.length}
              badgeClass="bg-red-100 text-red-700"
              cards={byStage.attention}
              empty=""
            />
          )}
          <StorySection
            title="Recently Published"
            badge={byStage.published.length}
            badgeClass="bg-emerald-100 text-emerald-700"
            cards={[...byStage.published].reverse().slice(0, 8)}
            empty="Nothing published yet"
            limit={8}
          />
        </div>
      </div>
    </div>
  );
}
